#!/usr/bin/env python3
"""
test_report_risk_group.py

The risk group of a disease (bin/report_builder/risk_group.py): what the tables of a panel say,
read from the findings of the report. Made-up tables, and those of every panel that has
them where its files are on this machine.

  1. the tables        what is refused; the disease group the head names
  2. the rules         made-up rules with the groups written here by hand; double-hit counts
                       letters; the sentence for a target both of whose lesions are found
  3. all combinations  of the lesions of a panel, found or not: the first rule that is met; and
                       with each lesion not read as well: a group is given where every way the
                       missing ones could turn out leads to it, the last group only with all
  4. the copies        against what the hypothesis expects, not two; the two tables that do not
                       agree, no share of tumour cells, no bin, a share below the one asked for
  5. the variant       a source says it; one was not asked; a germline candidate; a gene not read
  6. the junction      under each spelling of a locus and in either order; outside the starting
                       view; matched by band; a name two pairs share. Every read whole on GRCh38 at a
                       place no table lists is "not read": it makes no group, and keeps the last one
                       from being given. At a listed place ("not an event") the lesion is absent, the
                       last group can be given, and the card says what the junction is; beside a true
                       junction of the same pair the lesion is found, beside one that is not read it is
                       not read. One read split, and it is there; without the fact it is there as well
  8. the measured share the share of tumour cells of the sample sheet stands in for one the fit does
                       not state, and for nothing else; the card names its source; a low share
  7. in a browser      the constructed example (made up; no patient) with made-up rules: the card
                       follows the hypothesis chosen, the words beside the tier, the line over the
                       germline candidates, in the final report too; without a group nothing. The card is left
                       out of the final report until the reader includes it; then it is there as the
                       chosen hypothesis gives it, on the page and by the command line alike
"""

import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

import final_driver
import panel_blocks

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "bin" / "report_builder"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
sys.path.insert(0, str(BUILDER))
import build_report      # noqa: E402
import final_report      # noqa: E402
import report_config     # noqa: E402
import risk_group        # noqa: E402

PASSES, FAILURES = 0, []
WORDS = ("not stated", "not assessed", "none")


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(f"{name} {detail}".strip()[:900])
        print("FAIL", FAILURES[-1])


LESIONS = """# Made up. For disease group Lymphoma.
lesion	read_from	target	condition	min_percent_of_tumour_cells	words	reference
loss_a	copies	GENE3	fewer copies than expected	20	GENE3 lost	ref 1
mut_a	small_variant	GENE3	a variant that a service reads as oncogenic or pathogenic	none	GENE3 mutated	ref 1
pair	junction	GENE1 with GENE2|LOC_LOCUS with GENE9	named	none	the pair	ref 2
more_b	copies	GENE2	more copies than expected	none	GENE2 gained	ref 2
one_c	copies	GENE5|GENE6	fewer copies than expected in either gene, and at least one copy left	none	one lost	ref 3
both_c	copies	GENE5|GENE6	no copy left in either gene	none	both lost	ref 3
"""
RULES = """# Risk group of a made-up disease: UP upper, MID middle, LOW lower. The first rule gives the group.
# Always one.
# GENE3 lost and mutated is one criterion. The report adds: both copies of GENE3 are hit.
order	group	criterion	any_of	and_any_of	words	reference
1	UP	A	loss_a|mut_a	none	GENE3 is hit	ref 1
2	UP	B	pair	more_b|one_c|both_c	the pair with another	ref 2
3	UP	C	both_c	none	both lost	ref 3
4	MID	none	pair|more_b|one_c	none	one alone	ref 4
5	LOW	none	none	none	none of them	ref 5
"""
DICTIONARY = """partner_a	partner_b	name	tier	risk_group
GENE1	GENE2	t(A;B)(p4;p3), constructed	defining	lymphoma: MID when alone
LOC_locus	GENE9	t(1;9)	risk	other: nothing | lymphoma: MID when alone
LOC_locus	GENE8	t(1;8)	risk	lymphoma: LOW
LOC_locus	GENE7	t(1;8)	risk
LOC_locus	GENE9	inv(9)(p1q2)	risk
"""


def written(folder, lesions=LESIONS, rules=RULES, dictionary=DICTIONARY):
    folder.mkdir(exist_ok=True)
    for name, text in ((risk_group.LESIONS, lesions), (risk_group.RULES, rules), (risk_group.DICTIONARY, dictionary)):
        (folder / f"{name}.tsv").write_text(text)
    return {name: folder / f"{name}.tsv" for name in (risk_group.LESIONS, risk_group.RULES, risk_group.DICTIONARY)}


def tables_(tmp):
    good = risk_group.read(written(tmp / "good"))
    check("1 the tables are read", good["disease"] == "Lymphoma" and len(good["lesions"]) == 6 and good["names"] == {"UP": "upper", "MID": "middle", "LOW": "lower"}, good["names"])
    check("1 a panel without them", risk_group.read({}) is None and not risk_group.applies(None, {"name": "Lymphoma"}))
    check("1 another disease group, or none", risk_group.applies(good, {"name": "lymphoma"}) and not risk_group.applies(good, {"name": "Myeloid"}) and not risk_group.applies(good, None))
    for name, more in (("no disease group in the head", {"lesions": LESIONS.replace("For disease group Lymphoma.", "")}),
                       ("a condition nobody can read", {"lesions": LESIONS.replace("more copies than expected", "many copies")}),
                       ("a condition of another kind", {"lesions": LESIONS.replace("\tnamed\t", "\tmore copies than expected\t")}),
                       ("a lesion twice", {"lesions": LESIONS + LESIONS.splitlines()[-1] + "\n"}),
                       ("a pair of one", {"lesions": LESIONS.replace("GENE1 with GENE2", "GENE1")}),
                       ("a rule with an unknown lesion", {"rules": RULES.replace("pair|more_b|one_c", "pair|other")}),
                       ("no last rule", {"rules": RULES.replace("5\tLOW\tnone\tnone", "5\tLOW\tnone\tpair")}),
                       ("a group without words", {"rules": RULES.replace("LOW lower", "DOWN lower")})):
        try:
            risk_group.read(written(tmp / "bad", **more))
            check(f"1 refused: {name}", False, "it was read")
        except risk_group.RiskError:
            check(f"1 refused: {name}", True)
    return good


def seen(tables, there, unread=()):
    """What `decide` is given for lesions that are there, not there, or not read. The copies of
    a gene are written so that the lesions of its target come out as asked."""
    observed, genes = {}, {}
    every = [(s, 100.0) for s in risk_group.STATES]
    for lesion in tables["lesions"]:
        name = lesion["lesion"]
        if lesion["read_from"] != "copies":
            observed[name] = [True, False] if name in unread else [name in there]
            continue
        genes.setdefault(tuple(lesion["targets"]), []).append(lesion)
    for target, of in genes.items():
        if any(x["lesion"] in unread for x in of):
            values = every
        else:
            wanted = [x["lesion"] in there for x in of]
            values = [next((s, 100.0) for s in risk_group.STATES if [risk_group.CONDITIONS[x["condition"]]([s] * len(target)) for x in of] == wanted)]
        for gene in target:
            observed[gene] = values
    return observed


def possible(tables, there):
    """Whether lesions can stand together: not where one target would need two states at once."""
    try:
        seen(tables, there)
        return True
    except StopIteration:
        return False


def first_met(tables, there):
    """The oracle: the rules read from the top, one after the other."""
    for rule in tables["rules"]:
        first, second = [x for x in rule["any_of"] if x in there], [x for x in rule["and_any_of"] if x in there]
        if (first or not rule["any_of"]) and (second or not rule["and_any_of"]):
            return rule
    return None


def rules_(tables):
    for there, group, rule, letters in ((set(), "LOW", 5, ""), ({"pair"}, "MID", 4, ""), ({"more_b"}, "MID", 4, ""), ({"pair", "more_b"}, "UP", 2, "B"), ({"loss_a"}, "UP", 1, "A"),
                                        ({"loss_a", "mut_a"}, "UP", 1, "A"), ({"both_c"}, "UP", 3, "C"), ({"pair", "both_c"}, "UP", 2, "BC"), ({"one_c", "more_b"}, "MID", 4, ""),
                                        ({"mut_a", "pair", "one_c"}, "UP", 1, "AB")):
        made = risk_group.decide(tables, seen(tables, there))
        check(f"2 {sorted(there)}", (made["group"], tables["rules"][made["rule"]]["order"], "".join(made["criteria"])) == (group, rule, letters), made)
    for there, unread, group in ((set(), {"mut_a"}, None), ({"mut_a"}, {"pair", "more_b"}, "UP"), ({"pair"}, {"more_b"}, None), ({"pair"}, {"mut_a"}, None), ({"more_b"}, {"pair"}, None),
                                 ({"pair", "more_b"}, {"loss_a", "mut_a"}, "UP")):
        made = risk_group.decide(tables, seen(tables, there, unread))
        check(f"2 {sorted(there)} and {sorted(unread)} not read", made["group"] == group and all(made["lesions"][n] == risk_group.UNREAD for n in unread), made)
    found = {x["lesion"]: risk_group.FOUND for x in tables["lesions"]}
    check("2 both lesions of a target: the sentence of the head", risk_group.added(tables, found) == ["Both copies of GENE3 are hit."], risk_group.added(tables, found))
    check("2 one of them alone: no sentence", risk_group.added(tables, dict(found, mut_a=risk_group.ABSENT)) == [])


def combinations(name, tables, wanted=None):
    lesions = [x["lesion"] for x in tables["lesions"]]
    sets = [set(c) for n in range(len(lesions) + 1) for c in itertools.combinations(lesions, n)]
    sets = [s for s in sets if possible(tables, s)]
    if wanted:
        check(f"3 {name}: the combinations that can be", len(sets) == wanted, len(sets))
    wrong = []
    for there in sets:
        made, rule = risk_group.decide(tables, seen(tables, there)), first_met(tables, there)
        if made["group"] != rule["group"] or tables["rules"][made["rule"]] is not rule:
            wrong.append((sorted(there), made["group"]))
    check(f"3 {name}: all {len(sets)} combinations give the first rule that is met", not wrong, wrong[:3])
    last, top, n, wrong = tables["rules"][-1]["group"], tables["rules"][0]["group"], 0, []
    targets = {}
    for x in tables["lesions"]:
        targets.setdefault(tuple(x["targets"]) if x["read_from"] == "copies" else (x["lesion"],), []).append(x["lesion"])
    for k in range(1, len(targets) + 1):
        for left in itertools.combinations(targets, k):
            unread = {m for t in left for m in targets[t]}
            done = set()
            for there in sets:
                known = frozenset(there - unread)
                if known in done:
                    continue
                done.add(known)
                n += 1
                made = risk_group.decide(tables, seen(tables, known, unread))
                ways = {first_met(tables, s)["group"] for s in sets if s - unread == known}
                want = ways.pop() if len(ways) == 1 else None
                sure = first_met(tables, known)["group"] == top
                if made["group"] != want or made["group"] == last or (sure and made["group"] != top) or any(made["lesions"][u] == risk_group.ABSENT for u in unread):
                    wrong.append((sorted(known), sorted(unread), made["group"], want))
    check(f"3 {name}: {n} cases with lesions that were not read", not wrong and n > len(sets), wrong[:3])


TEXT = {n: n + " {said}" for n in risk_group.TEXTS}
TEXT.update(no_share="no_share", no_junction="no_junction", in_cells=" in {share}", outside_view="outside_view {name} {molecules}", by_band="by_band {name}", whole="whole {name}", known_place="{name}: not {article} {pair}", unasked="unasked {n}",
            germline="germline {change}", no_variant="no_variant {n}", left_out="left_out {reason}", no_depth="no_depth", not_built="not_built {reason}", no_gene="no_gene")


def held(**columns):
    n = len(next(iter(columns.values())))
    return {"rows": n, "names": list(columns), "column": lambda c: columns[c], "following": None}


def regions(total="2", here="2", expected="2", apart="0.05", cells="not applicable", name="GENE2,GENE3"):
    return held(region=[name], copy_number_total_copies=[total], copies_here=[here], copies_here_expected=[expected], mean_copies_measured_minus_predicted=[apart],
                copies_here_said=["as said"], copies_measured_here=["1.9"], copy_number_cell_fraction=[cells])


def reader(tables, share="0.80", entries=None, **given):
    given.setdefault("cn_hypotheses", held(hypothesis=["1"], purity=[share]))
    entries = {**{t: {"status": "built", "key": ["id"], "default_filters": {}, "title": t} for t in given}, **(entries or {})}
    return risk_group.Findings(tables, given, entries, TEXT, WORDS, 0.35, None)


def copies(tables):
    def of(share="0.80", gene="GENE3", **more):
        return reader(tables, share, gene_regions=regions(**more)).copies(gene, "1")
    S = risk_group.STATES
    check("4 as expected", of()[0] == [(S[2], 100.0)], of())
    check("4 one lost, with its share of the tumour cells", of(total="1", here="1", cells="0.40")[0] == [(S[1], 50.0)], of(total="1", here="1", cells="0.40"))
    check("4 none left", of(total="0", here="0", cells="0.80")[0] == [(S[0], 100.0)])
    check("4 four copies where four are expected are no gain, and two are a loss",
          of(total="4", here="4", expected="4")[0][0][0] == S[2] and of(total="2", here="2", expected="4", cells="0.8")[0][0][0] == S[1])
    check("4 one copy where one is expected is no loss", of(total="1", here="1", expected="1")[0][0][0] == S[2])
    for name, more, word in (("the gene-level table does not agree", {"here": "not settled"}, "disagree"), ("none left by the depth of the gene alone", {"total": "2", "here": "0"}, "disagree"),
                             ("the depth lies elsewhere", {"apart": "-0.60"}, "disagree"), ("no bin", {"total": "not assessed: no bin"}, "no_bin"), ("no share of tumour cells", {"share": "not estimable"}, "no_share"),
                             ("no region", {"gene": "GENE77"}, "no_gene")):
        got = of(**more)
        check(f"4 not read: {name}", len(got[0]) == 4 and got[1].startswith(word), got)
    lacking = reader(tables, entries={"gene_regions": {"status": "not run", "reason": "why", "title": "T"}}).copies("GENE3", "1")
    check("4 not read: the table was not made", len(lacking[0]) == 4 and lacking[1] == "not_built why", lacking)

    def loss(**more):
        observed, said = reader(tables, gene_regions=regions(name="GENE2,GENE3,GENE5,GENE6", **more), variants_pass=variants(), rearrangement_events=events([])).under("1")
        return risk_group.decide(tables, observed)["lesions"]["loss_a"], said["loss_a"]
    check("4 a loss in more tumour cells than asked for", loss(total="1", here="1", cells="0.40")[0] == risk_group.FOUND, loss(total="1", here="1", cells="0.40"))
    check("4 a loss in fewer than asked for", loss(total="1", here="1", cells="0.12") == (risk_group.ABSENT, "below GENE3: as said in 15"), loss(total="1", here="1", cells="0.12"))
    check("4 a loss without a share", loss(total="1", here="1", cells="not stated")[0] == risk_group.UNREAD and loss(total="1", here="1", cells="not stated")[1].startswith("no_cell_share"))


def measured(tables):
    def of(fit, sheet):
        findings = risk_group.Findings(tables, {"cn_hypotheses": held(hypothesis=["1"], purity=[fit]), "gene_regions": regions(name="GENE2,GENE3,GENE5,GENE6", total="1", here="1", cells="0.40"),
                                                "variants_pass": variants(), "rearrangement_events": events([])},
                                       {t: {"status": "built", "key": ["id"], "default_filters": {}, "title": t} for t in ("cn_hypotheses", "gene_regions", "variants_pass", "rearrangement_events")},
                                       dict(TEXT, share="fit {share}", share_measured="sheet {share}", no_share="no_share", read_under="under {key}"), WORDS, 0.35, None, sheet)
        card = risk_group.make(tables, {"name": "Lymphoma"}, {"always": [], "material": "Sorted.", "low_share": 50.0, "low_words": "below {limit}, provisional"}, findings, "")["by"]["1"]
        return card["share"], card["low"], next(x for x in card["lesions"] if x["lesion"] == "loss_a")["state"], card["group"]
    F, U = risk_group.FOUND, risk_group.UNREAD
    check("8 no share anywhere: not read, and no group", of("not estimable", None)[:3] == ("no_share", None, U) and of("not estimable", None)[3] is None, of("not estimable", None))
    check("8 the measured share stands in, and is named as such", of("not estimable", 80.0)[:3] == ("sheet 80", None, F) and of("not estimable", 80.0)[3], of("not estimable", 80.0))
    check("8 the share of the fit stands where there is one", of("0.70", 20.0)[:3] == ("fit 70", None, F), of("0.70", 20.0))
    check("8 a low share says the limit, from either source", of("not estimable", 40.0)[1] == of("0.40", None)[1] == "below 50, provisional", of("not estimable", 40.0))
    sheet, prepare = (REPO / "assets" / "sample_sheet_columns.tsv").read_text(), (REPO / "subworkflows" / "local" / "prepare_input.nf").read_text()
    flow, module = (REPO / "workflows" / "al_awgs.nf").read_text(), (REPO / "modules" / "local" / "sample_sheet_row.nf").read_text()
    check("8 the column of the sheet reaches the card alone, through the environment, and no message repeats it",
          f"\n{risk_group.MEASURED}\t" in sheet and flow.count(risk_group.MEASURED) == 1 and "tumour_percent=STATED_TUMOUR_PERCENT" in module and "env('STATED_TUMOUR_PERCENT')" in module
          and "${row.tumour_percent}" not in prepare and not [f for f in (REPO / "subworkflows").rglob("*.nf") if f.name != "prepare_input.nf" and risk_group.MEASURED in f.read_text()])


def variants(genes=(), sources=(), unasked=()):
    return held(Gene=list(genes), service_sources=list(sources), service_unasked=list(unasked), id=[str(n) for n in range(len(genes))])


def variant(tables):
    lesion = next(x for x in tables["lesions"] if x["read_from"] == "small_variant")

    def of(**given):
        return reader(tables, **given).variant(lesion)
    check("5 a source says it", of(variants_pass=variants(["GENE3"], ["2"], ["0"]))[0] == [True])
    check("5 none says it", of(variants_pass=variants(["GENE3", "GENE4"], ["0", "3"], ["0", "0"])) == ([False], "no_variant 1"))
    check("5 no variant at all", of(variants_pass=variants()) == ([False], "no_variant 0"))
    for name, given, word in (("a source was not asked", {"variants_pass": variants(["GENE3"], ["0"], ["2"])}, "unasked 1"),
                              ("it stands among the germline candidates", {"variants_pass": variants(), "germline_candidates": variants(["GENE3"], ["1"], ["0"])}, "germline GENE3"),
                              ("the gene is a target the run left out", {"variants_pass": variants(), "not_assessed": held(name=["GENE3"], reason=["why"])}, "left_out why"),
                              ("no base of it has the depth", {"variants_pass": variants(), "qc_region_depth": held(region=["GENE2,GENE3"], pct_at_15=["0.0"])}, "no_depth")):
        got = of(**given)
        check(f"5 not read: {name}", got == ([True, False], word), got)


def events(rows):
    cells = [dict(zip(("known_pair", "side_a_name", "side_b_name", "tier", "shown"), r)) for r in rows]
    return held(**{n: [c[n] for c in cells] for n in ("known_pair", "side_a_name", "side_b_name", "tier", "shown")},
                support_molecules=["5"] * len(rows), support_reads=["6"] * len(rows), id=[str(n) for n in range(len(rows))])


def whole_on_hg38(tables, lesion):
    """One event of two records, and one of one: what each says of its reads on GRCh38."""
    pair, other = ("t(1;9)", "LOC", "GENE9", "risk", "yes"), ("not stated", "X", "Y", "not stated", "yes")

    def of(said, tier="risk", column=risk_group.WHOLE):
        listed = events([other, (*pair[:3], tier, "yes")])
        listed["names"].append("record_rows")
        plain = listed["column"]
        listed["column"] = lambda c: ["0", "2,1"] if c == "record_rows" else plain(c)
        records = held(sv_id=["a", "b", "c"], **({column: ["no", *said]} if column else {}))
        findings = reader(tables, rearrangement_events=listed, junctions=records, variants_pass=variants(),
                          gene_regions=regions(name="GENE2,GENE3,GENE5,GENE6"), qc_region_depth=held(region=["GENE3"], pct_at_15=["100"]))
        observed, words = findings.under("1")
        made = risk_group.decide(tables, observed)
        return findings.junction(lesion), made["lesions"][lesion["lesion"]], made["group"], words[lesion["lesion"]]
    F, U, known = risk_group.FOUND, risk_group.UNREAD, "t(1;9): not a t(1;9)"
    got = of(["yes", "yes"])
    check("6 every read whole on GRCh38, a place no table lists: not read, and no group follows", got == (([True, False], "whole t(1;9)"), U, None, "whole t(1;9)"), got)
    got = of(["yes", "yes"], risk_group.NOT_AN_EVENT)
    check("6 every read whole on GRCh38, a listed place: absent, and the last group is given", got == (([False], known), risk_group.ABSENT, "LOW", known), got)
    for name, got in (("one record with a read that is split", of(["yes", "no"])), ("the reads of one record not counted", of(["yes", "not counted"])),
                      ("the reads not counted", of(["not counted", "not counted"])), ("without the fact", of(["", ""], column=None))):
        check(f"6 {name}: it is there, and makes its group", got == (([True], "t(1;9)"), F, "MID", "t(1;9)"), got)


def junction(tables):
    lesion = next(x for x in tables["lesions"] if x["read_from"] == "junction")

    def of(*rows):
        return reader(tables, rearrangement_events=events(rows), entries={"rearrangement_events": {"status": "built", "key": ["id"], "title": "E",
                      "default_filters": {"shown": {"kind": "in", "values": ["yes"]}}}}).junction(lesion)
    for spelled in ("LOC", "LOC_locus", "LOC_LOCUS", "loc", "Loc_Locus"):
        for sides in ((spelled, "GENE9"), ("gene9", spelled), (spelled, "GENE8,GENE9")):
            check(f"6 {sides}", of(("t(1;9)", *sides, "risk", "yes"))[0] == [True], of(("t(1;9)", *sides, "risk", "yes")))
    check("6 no event", of() == ([False], "no_junction"))
    check("6 without the name", of(("not stated", "LOC", "GENE9", "not stated", "yes")) == ([False], "no_junction"))
    name = "t(A;B)(p4;p3), constructed"
    listed, true = (name, "GENE1", "GENE2", risk_group.NOT_AN_EVENT, "yes"), (name, "GENE2", "GENE1", "defining", "yes")
    known = f"{name}: not a t(A;B)"
    check("6 a listed place alone: absent, with the pair without its bands", of(listed) == ([False], known), of(listed))
    check("6 a listed place beside a true junction of the pair: found, in either order", of(listed, true) == of(true, listed) == ([True], name), of(listed, true))
    check("6 a listed place beside one outside the starting view: not read", of(listed, (*true[:4], "no")) == ([True, False], f"outside_view {name} 5; {known}"), of(listed, (*true[:4], "no")))
    check("6 the article", of(("inv(9)(p1q2)", "LOC", "GENE9", risk_group.NOT_AN_EVENT, "yes")) == ([False], "inv(9)(p1q2): not an inv(9)"), of(("inv(9)(p1q2)", "LOC", "GENE9", risk_group.NOT_AN_EVENT, "yes")))
    whole_on_hg38(tables, lesion)
    check("6 outside the starting view", of(("t(1;9)", "LOC", "GENE9", "risk", "no")) == ([True, False], "outside_view t(1;9) 5"))
    check("6 by band alone", of(("t(1;9)", "LOC", "9q34", "risk?", "yes")) == ([True, False], "by_band t(1;9)"))
    check("6 another pair", of(("t(1;8)", "LOC", "GENE8", "risk", "yes")) == ([False], "no_junction"))
    table = SimpleNamespace(names=["n", "a", "b"], column=lambda c: {
        "n": ["t(1;9)", "t(1;8)", "t(1;8)", "t(1;8)", "not stated"], "a": ["LOC", "GENE8", "LOC_LOCUS", "x", "LOC"], "b": ["GENE9", "loc", "GENE7", "y", "GENE9"]}[c])
    got = risk_group.cells(tables, ("n", "a", "b"), table)
    check("6 the words beside the tier, by the pair where two share a name", got == ["Lymphoma: MID when alone", "Lymphoma: LOW", "none", "none", "none"], got)


def panels():
    named = panel_blocks.having(risk_group.RULES)
    check("3 a panel has the tables", bool(named) and all(panel_blocks.stated(p, k) for p in named for k in (risk_group.LESIONS, risk_group.RULES)), named)
    for panel in [p for p in named if panel_blocks.here(p)]:
        files = {k: panel_blocks.path(panel, k) for k in (risk_group.LESIONS, risk_group.RULES, risk_group.DICTIONARY)}
        for key in files:
            check(f"3 {panel}: the MD5 of {key}", panel_blocks.checksum_holds(panel, key))
        tables = risk_group.read(files)
        combinations(panel, tables, 192)
        rows = report_config.read_asset(REPO / "assets" / "report_disease_groups.tsv", ["group", "always"])
        row = next((r for r in rows if r["group"] == tables["disease"]), None)
        check(f"3 {panel}: the sentences that always stand are lines of the head", row is not None and all(
            len([h for h in tables["heads"] if h.startswith(s)]) == 1 for s in row["always"].split("|")), row)
        both = {x["lesion"]: risk_group.FOUND for x in tables["lesions"]}
        check(f"3 {panel}: a sentence is added where both lesions of a target are found", len(risk_group.added(tables, both)) == 1, risk_group.added(tables, both))
        pairs = [(x["lesion"], pair) for x in tables["lesions"] if x["read_from"] == "junction" for pair in x["targets"]]
        words = risk_group.words_by_row(tables)
        lost = [p for p in pairs if not [w for w in words if risk_group.same_pair(w[1], p[1]) and w[2]]]
        check(f"3 {panel}: every pair of a lesion has a row in the dictionary, with words", pairs and not lost, len(lost))
    flow = (REPO / "workflows" / "al_awgs.nf").read_text()
    check("3 the workflow hands the tables to the report of such a panel", all(f"named['{k}'] = " in flow for k in (risk_group.LESIONS, risk_group.RULES, risk_group.DICTIONARY)))


LOOK = """() => { const text = e => e ? e.innerText.replace(/\\s+/g, ' ').trim() : null, node = document.querySelector('.cr-panel[data-panel="risk"]');
  return { group: (node.querySelector('[data-risk]') || { dataset: {} }).dataset.risk, head: text(node.querySelector('.cr-line')), rule: text(node.querySelector('[data-rule]')), text: text(node), there: !!node.firstChild,
    lesions: Array.from(node.querySelectorAll('[data-lesion]')).map(r => [r.dataset.lesion, r.dataset.lesionState, text(r.lastElementChild)]), wide: document.documentElement.scrollWidth - window.innerWidth }; }"""


def drive(report, out_json):
    from playwright.sync_api import sync_playwright
    seen_ = {"errors": [], "by": {}}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("pageerror", lambda e: seen_["errors"].append(str(e)))
        page.goto(Path(report).resolve().as_uri() + "/index.html")
        page.wait_for_function("() => window.REPORT_PAGE")
        page.wait_for_timeout(800)
        if os.environ.get("RISK_PICTURE") and page.evaluate(LOOK)["there"]:
            page.screenshot(path=os.environ["RISK_PICTURE"])
        tick = '[data-panel="risk"] input[type=checkbox]'
        seen_["ticked"] = page.evaluate("(s) => { const b = document.querySelector(s); return b ? b.checked : null; }", tick)
        if seen_["ticked"] is not None:
            page.click(tick)
        for key in json.loads(os.environ["REPORT_PLAN"]):
            page.evaluate("(k) => REPORT_PAGE.choose('cn_hypotheses', k)", key)
            page.wait_for_timeout(500)
            seen_["by"][key] = page.evaluate(LOOK)
        page.click('.cr-tablink[data-tab="germline"]')
        page.wait_for_timeout(700)
        seen_["germline"] = page.evaluate("() => document.querySelector('.cr-tab[data-tab=\"germline\"]').innerText")
        page.click('.cr-tablink[data-tab="genes"]')
        page.wait_for_timeout(700)
        page.evaluate("() => Array.from(document.querySelectorAll('button')).filter(b => b.textContent === 'Show all genes').forEach(b => b.click())")
        page.wait_for_timeout(500)
        seen_["genes"] = page.evaluate("() => Array.from(document.querySelectorAll('[data-panel=\"genes\"] .cr-reading')).map(n => n.innerText).filter(t => t.includes('MID when'))")
        page.click('.cr-tablink[data-tab="rearrangements"]')
        page.wait_for_timeout(900)
        seen_["events"] = page.evaluate("() => Array.from(document.querySelectorAll('.cr-tab[data-tab=\"rearrangements\"] .rt-remark')).map(n => n.innerText).filter(t => t.includes('MID when'))")
        page.evaluate("""() => { let n = Array.from(document.querySelectorAll('.cr-tab[data-tab="rearrangements"] .rt-remark')).filter(x => x.innerText.includes('MID when'))[0];
          if (!n) { return; }
          while (n && !n.querySelector('input[type=checkbox]')) { n = n.parentElement; } n.querySelector('input[type=checkbox]').click(); }""")
        page.click("#final-open")
        page.wait_for_timeout(1500)
        seen_["final"] = page.evaluate("() => document.querySelector('#final-body').innerText")
        seen_["paper"] = page.evaluate(final_driver.PAPER)
        with page.expect_download() as saved:
            page.evaluate("() => document.getElementById('selection-save').click()")
        saved.value.save_as(str(Path(out_json).with_suffix(".selection.json")))
        if seen_["ticked"] is not None and os.environ.get("RISK_PICTURE"):
            page.locator('[data-part="risk"]').screenshot(path=os.environ["RISK_PICTURE"].replace(".png", "_final.png"))
        browser.close()
    Path(out_json).write_text(json.dumps(seen_))


def built(tmp, group):
    folder = tmp / ("with" if group else "without")
    with zipfile.ZipFile(ZIP) as zf:
        zf.extractall(folder)
    case = folder / "constructed_case"
    manifest = final_report.read_manifest(case / "report")
    if group:
        sheet = next((case / "published").rglob("*.sample_sheet.tsv"))
        sheet.write_text(sheet.read_text() + f"Disease group\tdisease_group\t{group}\tmade up\n")
    (case / "assets" / "report_disease_groups.tsv").write_text(
        "group\tmaterial\tlow_share\tlow_words\talways\ttable\ttable_words\tbasis\nLymphoma\tSorted cells.\t99\tThat is low.\tAlways one\tgermline_candidates\tInherited and acquired: not told apart.\tmade up\n")
    ours = written(case / "rules")
    handed = [p for name, of in sorted(manifest["rule_files"].items()) for p in ("--rule-file", f"{name}=rules/{of['file']}")] + [p for n, f in ours.items() for p in ("--rule-file", f"{n}={f.relative_to(case)}")]
    common = ["--inputs", "inputs.tsv", "--assets", "assets", "--vendor", str(REPO / "assets" / "vendor"), *handed]
    done = subprocess.run([sys.executable, str(BUILDER / "build_report.py"), "--case", manifest["case"], "--panel", manifest["panel"], *common, "--outdir", "built"], cwd=case, capture_output=True, text=True)
    check(f"7 the report is built, group {group}", done.returncode == 0, done.stderr[-600:])
    if done.returncode:
        return None
    said = subprocess.run([sys.executable, str(BUILDER / "check_report.py"), "--report", "built", *common], cwd=case, capture_output=True, text=True)
    bad = [line for line in said.stdout.splitlines() if "risk" in line]
    check(f"7 the check of the report works the card out again, group {group}", not bad and "Traceback" not in said.stderr, (bad, said.stderr[-400:]))
    return case / "built"


def pages(tmp):
    env = Path(os.environ.get("REPORT_TEST_ENV") or DEFAULT_ENV)
    if not (env / "bin" / "python").is_file():
        check("7 the browser is there (REPORT_TEST_ENV)", False)
        return
    seen_ = {}
    for group in ("Lymphoma", None):
        report = built(tmp, group)
        if report is None:
            return
        manifest = final_report.read_manifest(report)
        keys = list(manifest["risk"]["by"]) if manifest["risk"] else ["1"]
        out = tmp / "seen.json"
        done = subprocess.run([str(env / "bin" / "python"), str(Path(__file__).resolve()), "--drive", str(report), str(out)], capture_output=True, text=True,
                              env=dict(os.environ, REPORT_PLAN=json.dumps(keys), PLAYWRIGHT_BROWSERS_PATH=os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or str(env / "browsers")))
        check(f"7 the browser went through it, group {group}", done.returncode == 0, done.stderr[-600:])
        if done.returncode:
            return
        seen_[group] = json.loads(out.read_text())
        check(f"7 no error of the page, group {group}", not seen_[group]["errors"], seen_[group]["errors"][:3])
        if group:
            risk = manifest["risk"]
            for key, now in risk["by"].items():
                at = seen_[group]["by"][key]
                check(f"7 hypothesis {key}: the card is the one of the hypothesis", at["group"] == (now["group"] or "") and sorted(x[:2] for x in at["lesions"]) == sorted([x["lesion"], x["state"]] for x in now["lesions"])
                      and (now["rule"] or "") in (at["rule"] or "") and "Always one." in at["text"] and "Sorted cells." in at["text"], at)
            check("7 the card differs between hypotheses", len({json.dumps(x["lesions"]) for x in seen_[group]["by"].values()}) > 1)
            check("7 a low share is said beside the group", "That is low." in seen_[group]["by"][keys[0]]["head"], seen_[group]["by"][keys[0]]["head"])
            check("7 the card fits the page", all(x["wide"] <= 0 for x in seen_[group]["by"].values()))
            check("7 the line over the germline candidates", "not told apart" in seen_[group]["germline"])
            check("7 the words beside the tier, on their tab and in the tab of the genes", len(seen_[group]["events"]) >= 1 and len(seen_[group]["genes"]) == 1, (seen_[group]["events"], seen_[group]["genes"]))
            check("7 the card is left out until the reader includes it", seen_[group]["ticked"] is False)
            last = risk["by"][keys[-1]]
            paper = final_driver.words(seen_[group]["paper"])
            check("7 included: the card as the chosen hypothesis gives it", "Risk group of Lymphoma" in paper and last["results"]["group"] in paper and last["share"] in paper
                  and all(x["words"] in paper for x in last["lesions"]) and f"hypothesis {keys[-1]}" in paper, paper[:1500])
            chosen_file = out.with_suffix(".selection.json")
            line = subprocess.run([sys.executable, str(REPO / "bin" / "render_final_report.py"), "--report", str(report), "--selection", str(chosen_file), "--out", str(tmp / "line.html")], capture_output=True, text=True)
            page_ = (tmp / "line.html").read_text() if line.returncode == 0 else ""
            part = re.compile(r'<section[^>]*data-block="risk".*?</section>', re.S)
            ours, theirs = (part.findall(t) for t in (page_, seen_[group]["paper"]))
            check("7 the command line writes the same card", len(ours) == len(theirs) == 1 and final_driver.words(ours[0]) == final_driver.words(theirs[0]) and "not accepted" not in line.stderr, (line.stderr[-300:], ours[:1], theirs[:1]))
            stored = json.loads(chosen_file.read_text())
            stored["tables"]["risk_group"][0]["cells"]["group"] = "ANOTHER"
            model = final_report.final_model(manifest, report, stored)
            check("7 a card that reads otherwise than when it was included is said", [(c["table"], c["column"], c["was"]) for c in model["changed"] if c["table"] == "risk_group"] == [("risk_group", "group", "ANOTHER")], model["changed"][:3])
            stored["tables"]["risk_group"] = []
            check("7 without the tick there is no card", final_report.final_model(manifest, report, stored)["risk"] == [])
            check("7 and in the final report", "MID when alone" in seen_[group]["final"], seen_[group]["final"][-300:])
        else:
            one = seen_[group]
            check("7 without a group there is no card, no line and no word of it", manifest["risk"] is None and not one["by"]["1"]["there"] and one["ticked"] is None and "Risk group of" not in one["final"] and "not told apart" not in one["germline"]
                  and not one["events"] and not one["genes"] and "MID when" not in one["final"] and all(risk_group.COLUMN not in t.get("columns", []) for t in manifest["tables"]))


def main():
    with tempfile.TemporaryDirectory(prefix="risk_group_") as folder:
        tables = tables_(Path(folder))
        rules_(tables)
        combinations("made-up rules", tables)
        copies(tables)
        measured(tables)
        variant(tables)
        junction(tables)
        panels()
        pages(Path(folder))
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        sys.exit(drive(*sys.argv[2:4]))
    sys.exit(main())
