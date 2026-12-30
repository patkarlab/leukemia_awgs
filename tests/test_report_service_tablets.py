#!/usr/bin/env python3
"""
test_report_service_tablets.py

Tests the small coloured words that say in the line of a variant what the
outside services and the databases know of it:
bin/report_builder/service_tablets.py and its two tables,
assets/report_tablets.tsv and assets/report_tablet_rules.tsv. Every variant,
answer and value is made up; nothing is asked of any service.

  1. the tables of the repository    the ten tablets in their order; a basis
                                     for every rule; the limits of the scores
  2. why a service says nothing      every reason of
                                     small_variant_service_rules.tsv reads as
                                     failed or as not asked, never as a
                                     service that holds no record
  3. the tablets of a row            the words and levels; what counts; what
                                     does not; what the text says
  4. sources that disagree           the strongest is shown, all are said
  5. no record, not asked, failed    three states that differ; a run without
                                     answers
  6. what the tables are refused for a kind, a level, a match, a tablet
                                     without a rule for every other value
  7. the words of the final report   the same by the page's engine and by the
                                     command line, for every level (node is
                                     taken from REPORT_TEST_ENV/bin or the path)
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin" / "report_builder"))
import column_store      # noqa: E402
import report_config     # noqa: E402
import service_blocks    # noqa: E402
import service_tablets   # noqa: E402

DONE = [0, 0]
TABLE = "variants_pass"
WORDS = ("not assessed", "none", ".", "unknown")
NAMES = {t: t for t in ("GeneBe", "MobiDetails", "CancerVar", "OncoKB")}


def check(name, ok, more=""):
    DONE[0 if ok else 1] += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f"  {more}"))


def read(assets):
    return service_tablets.read(SimpleNamespace(assets=Path(assets), files={}))


def answers(**said):
    """The answers to one variant: an answer (a dict), the word None for no record, or
    a text, which is the reason there is no answer."""
    out = {}
    for service in NAMES:
        got = said.get(service, "")
        if got is None:
            out[service] = {"state": "no record", "note": f"{service} holds no record of this variant", "answer": {}}
        elif isinstance(got, str):
            out[service] = {"state": "not assessed", "note": got or f"the service {service} is switched off for this run (parameter p)"}
        else:
            out[service] = {"state": "answer", "note": "", "answer": got}
    return out


def main():
    work = Path(tempfile.mkdtemp(prefix="tablets_", dir=os.environ.get("TMPDIR")))
    try:
        held = read(REPO / "assets")
        tablets, rules = held["tablets"], held["rules"]
        check("1 the tablets and their order", [t["label"] for t in tablets] ==
              ["Hotspot", "OncoKB", "ClinVar", "ACMG", "CancerVar", "OncoVI", "AlphaMissense", "REVEL", "SpliceAI", "Population"])
        check("1 five sources count, and no score does", [t["id"] for t in tablets if t["kind"] == "counts"] == ["oncokb", "clinvar", "acmg", "cancervar", "oncovi"])
        check("1 every rule says what it rests on", all(len(r["basis"]) > 5 for l in rules.values() for r in l))
        blocks = service_blocks.Blocks([], {}, "not assessed")
        made = service_tablets.Tablets(held, TABLE, blocks, WORDS, "no record")
        limits = {n: [next(r["level"] for r in rules[n] if r["match"] != "none" and service_tablets.fits(r, v)) for v in values]
                  for n, values in (("alphamissense", ("0.9", "0.5", "0.1")), ("revel", ("0.7", "0.5", "0.290")), ("spliceai", ("0.5", "0.3", "0.1")))}
        check("1 a damaging score is pale red, one between is yellow, a low one green; a low one for splicing is grey",
              limits == {"alphamissense": ["warm", "uncertain", "benign"], "revel": ["warm", "uncertain", "benign"], "spliceai": ["warm", "uncertain", "neutral"]}, limits)

        reasons = {r["key"]: r["value"] for r in report_config.read_asset(REPO / "assets/small_variant_service_rules.tsv", ["rule", "key", "value"]) if r["rule"] == "services_reason"}
        failed = {"refused", "unreachable", "http", "not_read", "no_entry", "record_not_read", "down"}
        wrong = {k: made.state(v) for k, v in reasons.items() if made.state(v) != ("failed" if k in failed else "not asked")}
        check("2 each reason reads as failed or as not asked", not wrong and failed <= set(reasons), wrong)

        base = {n: "." for n in service_tablets.columns_of(held, TABLE)}

        def row(entries, **cells):
            cell = dict(base, **cells)
            got = made.row(lambda n: cell[n], entries)
            return {t[0]: t for t in json.loads(got[0])}, got[1:]
        said, facts = row(answers(OncoKB={"oncogenic": "Likely Oncogenic", "hotspot": True, "mutationEffect": {"knownEffect": "Made-up effect"}},
                                  GeneBe={"acmg_classification": "Pathogenic", "acmg_criteria": "PVS1,PM2", "revel_score": 0.9, "alphamissense_score": 0.1, "spliceai_max_score": 0.3}),
                          ClinVar="Uncertain_significance", OncoVI_Classification="Benign", Max_AF="0.00001", Consequence="missense_variant&splice_region_variant")
        levels = {k: v[2] for k, v in said.items()}
        check("3 the levels of a row", levels == {"hotspot": "strong", "oncokb": "warm", "clinvar": "uncertain", "acmg": "strong", "cancervar": "not asked", "oncovi": "benign",
                                                  "alphamissense": "benign", "revel": "warm", "spliceai": "uncertain", "population": "neutral"}, levels)
        check("3 two sources say it, one was not asked, and it is a hotspot", facts == ("2", "1", "yes"), facts)
        check("3 the words", [said[k][1] for k in ("hotspot", "oncokb", "clinvar", "acmg", "oncovi", "revel", "population")] ==
              ["yes", "Likely oncogenic", "Uncertain", "Pathogenic", "Benign", "0.90", "<0.01% (VEP)"], said)
        check("3 the criteria stand in the text", "PVS1,PM2" in said["acmg"][3] and "Made-up effect" in said["oncokb"][3], said["acmg"])
        said, facts = row(answers(GeneBe={"acmg_classification": "Likely_benign", "revel_score": 0.99, "alphamissense_score": 0.99, "spliceai_max_score": 0.99}, OncoKB=None, CancerVar=None))
        check("3 scores never count as a source", facts == ("0", "0", "no"), facts)
        said, _facts = row(answers(OncoKB={"oncogenic": "Likely Neutral"}, GeneBe={"acmg_classification": "Uncertain_significance"}))
        check("3 neutral is green and uncertain yellow", (said["oncokb"][2], said["acmg"][2]) == ("benign", "uncertain"), said)
        said, _facts = row(answers(), ClinVar="Conflicting_classifications_of_pathogenicity")
        check("3 conflicting classifications are not pathogenic", said["clinvar"][1:3] == ["Conflicting", "uncertain"], said["clinvar"])
        said, _facts = row(answers(), ClinVar="Likely_pathogenic")
        check("3 likely pathogenic is not pathogenic", said["clinvar"][1:3] == ["Likely pathogenic", "warm"], said["clinvar"])

        said, facts = row(answers(OncoKB=None), ClinVar="Benign", clinvar_ONC="Oncogenic")
        check("4 the strongest is shown and the other said", said["clinvar"][2] == "strong" and "Benign" in said["clinvar"][3] and facts[0] == "1", said["clinvar"])

        said, facts = row(answers(OncoKB=None), ClinVar="Uncertain_significance", clinvar_SCI="Tier_I_-_Strong")
        check("4 the clinical impact of ClinVar is shown where it says more than the germline classification", said["clinvar"][2] == "strong" and "Tier I" in said["clinvar"][1] and facts[0] == "1", said["clinvar"])
        said, _facts = row(answers(GeneBe={"revel_score": 0.9, "alphamissense_score": 0.9}), Consequence="frameshift_variant")
        check("4 a score made for missense variants is not shown for another one", all(said[k][1:4] == ["", "none", made.not_made_for] for k in ("revel", "alphamissense")), said)
        said, _facts = row(answers(), max_population_frequency="0.02")
        check("4 the gnomAD files answer where VEP gives no frequency, and are named", said["population"][1] == "2.00% (gnomAD files)", said["population"])
        said, _facts = row(answers(), Max_AF="0.02", max_population_frequency="0.01")
        check("4 two sources that differ: the first is shown with its name, both are said, none is called this report",
              said["population"][1] == "2.00% (VEP)" and "VEP: 2.00%. gnomAD files: 1.00%" in said["population"][3] and "this report" not in said["population"][3], said["population"])
        said, _facts = row(answers(), Max_AF="0.02", max_population_frequency="0.0200001")
        check("4 two sources that agree are both named", said["population"][1] == "2.00% (VEP, gnomAD files)", said["population"])

        # the filter of the record the frequency is from
        def record(**cells):
            return row(answers(), **cells)[0]["population"][1]
        files = dict(max_population_frequency="0.02", gnomade_highest_population_AF="0.02", gnomadg_highest_population_AF="0.01")
        check("6 the record of the frequency fails its own filter", record(**files, gnomade_FILTER="AS_VQSR", gnomadg_FILTER="PASS") == "2.00% (gnomAD files, gnomAD filter not passed)")
        check("6 the other record failing is nothing", record(**files, gnomade_FILTER="PASS", gnomadg_FILTER="AC0") == "2.00% (gnomAD files)")
        files["gnomadg_highest_population_AF"] = "0.02"
        check("6 two records carry it and one passes: nothing is said", record(**files, gnomade_FILTER="AS_VQSR", gnomadg_FILTER="PASS") == "2.00% (gnomAD files)")
        check("6 two records carry it and both fail", record(**files, gnomade_FILTER="AS_VQSR", gnomadg_FILTER="AC0") == "2.00% (gnomAD files, gnomAD filter not passed)")
        check("6 the frequency of VEP takes the record of the population it names", (record(Max_AF="0.02", Max_AF_Populations="gnomADg_SAS", gnomadg_FILTER="AC0", gnomade_FILTER="PASS"),
              record(Max_AF="0.02", Max_AF_Populations="gnomADe_SAS", gnomadg_FILTER="AC0", gnomade_FILTER="PASS"), record(Max_AF="0.02", Max_AF_Populations="SAS", gnomadg_FILTER="AC0")) ==
              ("2.00% (VEP, gnomAD filter not passed)", "2.00% (VEP)", "2.00% (VEP)"))
        for text in ("words alone", "words ; Nobody: A ~ b => C = PASS", "words ; VEP: A > b => C = PASS"):
            try:
                service_tablets.cautions(text, ["VEP"], "here")
                check(f"6 {text!r} is refused", False)
            except service_tablets.TabletError:
                check(f"6 {text!r} is refused", True)

        said, facts = row(answers(OncoKB=None, GeneBe=reasons["unreachable"].format(service="GeneBe", error="made up")))
        check("5 no record, not asked and failed are three states", (said["oncokb"][2], said["cancervar"][2], said["acmg"][2]) == ("none", "not asked", "failed"), said)
        check("5 the text of a failed service says why", "could not be reached" in said["acmg"][3], said["acmg"])
        check("5 what was not asked or failed is counted beside the sources", facts[:2] == ("0", "2"), facts)
        check("5 no source lists it: absent, which is an answer", said["population"][1:3] == ["absent", "neutral"], said["population"])
        store = column_store.table_of(list(base) + ["K"], dict({n: ["."] for n in base}, K=["1"]), 1)
        cells = service_tablets.cells_of(held, TABLE, store, None, blocks, WORDS, "the run made no file of answers")
        got = {t[0]: t for t in json.loads(cells["service_tablets"][0])}
        check("5 a run without answers says so, and calls nothing unknown to a service", got["oncokb"][2] == "not asked" and "no file of answers" in got["oncokb"][3]
              and got["clinvar"][2] == "none" and cells["service_hotspot"] == ["not assessed"], got)

        for name, file, old, new in (("a kind nobody knows", service_tablets.FILE, "\tcounts\t", "\tweighs\t"),
                                     ("a level nobody knows", service_tablets.RULE_FILE, "\tstrong\t", "\tred\t"),
                                     ("a match nobody knows", service_tablets.RULE_FILE, "\tequals\t", "\tsounds like\t"),
                                     ("a reason that reads as a value", service_tablets.RULE_FILE, "\tfailed\t", "\tstrong\t"),
                                     ("a tablet without a rule for any other value", service_tablets.RULE_FILE, "\toncokb\t6\tany\t".lstrip("\t"), "oncokb\t6\tequals\t")):
            for f in (service_tablets.FILE, service_tablets.RULE_FILE):
                shutil.copy(REPO / "assets" / f, work / f)
            text = (work / file).read_text()
            assert old in text, name
            (work / file).write_text(text.replace(old, new, 1))
            try:
                read(work)
                check(f"6 refused: {name}", False, "it was read")
            except service_tablets.TabletError:
                check(f"6 refused: {name}", True)

        entry = service_tablets.manifest_entry(held)
        cell = json.dumps([["hotspot", "yes", "strong", ""], ["hotspot", "no", "neutral", ""], ["oncokb", "Likely oncogenic", "warm", "Effect: <b>made up</b>"], ["clinvar", "", "none", ""],
                           ["acmg", "", "failed", "it did not answer"], ["cancervar", "", "not asked", ""], ["oncovi", "Benign", "benign", ""], ["no_such", "x", "uncertain", ""]])
        words = {"tablet_not_asked": "not asked", "tablet_failed": "failed", "tablet_no_record": "no record"}
        mine = service_tablets.said_of(cell, entry, words)
        check("7 the words", [t["said"] for t in mine] == ["Hotspot", "Hotspot no", "OncoKB Likely oncogenic", "ClinVar \u2013", "ACMG failed", "CancerVar not asked", "OncoVI Benign", "no_such x"],
              [t["said"] for t in mine])
        check("7 no record, not asked and failed differ in the text too", ["no record" in mine[3]["title"], "it did not answer" in mine[4]["title"], "not asked" in mine[5]["title"]] == [True] * 3, mine[3:6])
        env = os.environ.get("REPORT_TEST_ENV", "")
        node = next((str(p) for p in ([Path(env) / "bin/node"] if env else []) if p.is_file()), None) or shutil.which("node")
        check("7 node is there (REPORT_TEST_ENV, or node on the path)", node is not None)
        ran = subprocess.run([node or "node", "-e", "const E=require(process.argv[1]),a=JSON.parse(process.argv[2]);console.log(JSON.stringify(E.tabletsOf(a[0],a[1],a[2])))",
                              str(REPO / "bin/report_builder/assets/js/report_engine.js"), json.dumps([cell, entry, words])], capture_output=True, text=True)
        check("7 the page's engine says the same", ran.returncode == 0 and json.loads(ran.stdout) == mine, ran.stderr[-300:] or ran.stdout[:300])
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"{DONE[0]} passed, {DONE[1]} failed")
    return 1 if DONE[1] else 0


if __name__ == "__main__":
    sys.exit(main())
