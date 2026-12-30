#!/usr/bin/env python3
"""
test_pgx_entries.py

bin/pgx_entries.py and tools/check_pgx_named_positions.py on constructed files: made-up
entries, variants, drugs and answers.

pgx_entries.py
  1. a named position: a variant is read as one of the engine, in bases; a depth below
     the gate of the class, or a record that is no change of that one base, is a no call
     with its reason. Without a call the reads are counted: reference with enough reads
     and below the share of another base, else not assessed; a deletion counts as another
     base, a read or a base of low quality does not count; the row names its source
  2. the effect allele counts, whether it is the alternate or the reference base; the
     alternate base without a stated effect is no finding
     an effect allele above the frequency of the rules is "the common allele": genotype
     and meaning, a state of its own, no finding
  3. an entry of the engine keeps its words; its state follows its phenotype
  4. what it means: the row of the phenotype, a possible phenotype, an indeterminate one,
     several open ones, the row of two entries, the row "any", a sentence held back, one that another stands for;
     a prescriptive entry never takes the row "any"; an entry that was not assessed says so and nothing else
  5. no caller, a position that is not read, a depth below the gate of the entry: not
     assessed, with the reason, never negative; what stands in the reason stands once,
     and never in the detail too; positions with one reason share its sentence
  6. one copy: one allele, the gate of the single X
  7. an entry without a row in a table stops the step
     a corrected word stands in place of that of the panel's table; a correction of a
     text the panel's table no longer says, or of another column, stops the step
  10. in short, for the final report: genotype and phenotype in plain words, the positions
     with a finding alone, one sentence on the drug
  11. a class of alleles without a caller is named beside the meaning, unless the engine
     reads it at a position that had a call
check_pgx_named_positions.py
  8. a place, a base, a level, an allele or a genotype that is not that of the answers is
     named; an allele the annotation does not name is refused; the frequency is that of
     the population the rules choose; a row from a publication
The tables of the pipeline
  9. every entry of the panel has its groups, its meaning and a place to be read or a
     reason; what the laboratory decided stands in them
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "bin"), str(REPO / "tools")]
import pysam  # noqa: E402
from pgx_entries import NO_DIPLOTYPE  # noqa: E402
import check_pgx_named_positions as held  # noqa: E402

ENV_BIN = Path(os.environ.get("PYTHON", sys.executable)).parent
BCFTOOLS = str(ENV_BIN / "bcftools") if (ENV_BIN / "bcftools").exists() else "bcftools"
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def table(path):
    return list(csv.DictReader((ln for ln in Path(path).read_text().splitlines() if not ln.startswith("#")), delimiter="\t"))


def tsv(path, header, rows):
    path.write_text("\n".join("\t".join(map(str, r)) for r in [header.split()] + rows) + "\n")
    return path


def vcf(path, records, plain):
    head = ["##fileformat=VCFv4.2", '##FILTER=<ID=PASS,Description="p">', '##FILTER=<ID=LowQual,Description="p">', '##INFO=<ID=END,Number=1,Type=Integer,Description="e">',
            '##ALT=<ID=NON_REF,Description="n">'] + [f'##FORMAT=<ID={i},Number={n},Type={t},Description="x">' for i, n, t in
            (("GT", 1, "String"), ("GQ", 1, "Integer"), ("DP", 1, "Integer"), ("AF", "A", "Float"), ("PS", 1, "Integer"), ("MIN_DP", 1, "Integer"))] + \
        ["##contig=<ID=chrT,length=100000>", "##contig=<ID=chrU,length=100000>", "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS"]
    plain.write_text("\n".join(head + ["\t".join(map(str, r)) for r in sorted(records, key=lambda r: (r[0], r[1]))]) + "\n")
    subprocess.run([BCFTOOLS, "view", "-Oz", "-o", str(path), str(plain)], check=True, capture_output=True)
    subprocess.run([BCFTOOLS, "index", "-t", "-f", str(path)], check=True, capture_output=True)
    return path


with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    ENTRIES = [("PAIR1", "prescriptive", "chrT"), ("PAIR2", "prescriptive", "chrT"), ("STAR3", "prescriptive", "chrT"), ("STAR4", "informational", "chrT"), ("STAR5", "prescriptive", "chrT"),
               ("ALT1", "informational", "chrT"), ("REF1", "informational", "chrT"), ("NONE1", "informational", "chrT"), ("MIX1", "informational", "chrT"), ("LOW1", "prescriptive", "chrT"),
               ("BAD1", "informational", "chrT"), ("INS1", "informational", "chrT"), ("GAP1", "informational", "chrT"), ("REPEAT1", "informational", "chrT"), ("AWAY1", "informational", "chrT"),
               ("BARE1", "informational", "chrT"), ("ONEX", "informational", "chrU"), ("SHALLOW", "informational", "chrT"), ("HELD1", "informational", "chrT"), ("COUNT1", "informational", "chrT"), ("COUNT2", "informational", "chrT"),
               ("COMMON1", "informational", "chrT"), ("COMMON2", "informational", "chrT"), ("OTHER1", "informational", "chrT"), ("OTHER2", "informational", "chrT"), ("OTHER3", "informational", "chrT"),
               ("STAR6", "prescriptive", "chrT"), ("STAR7", "prescriptive", "chrT"), ("STAR8", "informational", "chrT"), ("STAR9", "prescriptive", "chrT"),
               ("STAR10", "informational", "chrT"), ("STAR11", "informational", "chrT"), ("STAR12", "informational", "chrT"), ("STAR13", "informational", "chrT"), ("STAR14", "informational", "chrT")]
    tsv(tmp / "entries.tsv", "symbol drug_class reporting_class key_variants evidence hg38_chrom hg38_start hg38_end",
        [[n, "a drug", c, "kv", "ev", ch, 1000 if ch == "chrU" else 0, 90000] for n, c, ch in ENTRIES])
    tsv(tmp / "groups.tsv", "entry drug_groups", [[n, "Two|One" if n == "ALT1" else "One"] for n, _c, _h in ENTRIES])
    calls = {"PAIR1": ("*1/*3", "Intermediate Metabolizer"), "PAIR2": ("*1/*2", "Possible Intermediate Metabolizer"), "STAR3": ("*1/*1", "Normal Metabolizer"), "STAR4": ("*1/*9", "Indeterminate"),
             "STAR5": ("*1/*2 OR *3/*4", "Intermediate Metabolizer OR Poor Metabolizer"),
             "STAR6": ("*1/*17", "Rapid Metabolizer"), "STAR7": ("not assessed", "not assessed"), "STAR8": ("not assessed", "not assessed"), "STAR9": ("*1/*2 OR *3/*4", "Intermediate Metabolizer OR Rapid Metabolizer"),
             "STAR10": ("*1/*5", "Possible Decreased Function"), "STAR11": ("*1/*14", "Increased Function"), "STAR12": ("*1/*1", "Normal Function"), "STAR13": ("*1/*5", "Indeterminate"),
             "STAR14": ("*1/*5 OR *1/*14", "Poor Function OR Increased Function")}
    head = ("entry row_type diplotype phenotype not_assessed_reason reporting_class reporting_class_design class_reason gene_mean_depth gene_min_depth subpanel_mean_depth "
            "subpanel_min_depth no_call_positions positions_defining phase_statement engine engine_version status origin_note")

    def engine_table(path, calls=calls, sub="60", without=()):
        rows = []
        for n, c, _h in ENTRIES:
            dip, phen = calls.get(n, ("no caller text", "no caller text"))
            star = n in calls
            rows.append([n, "entry", dip, phen, "." if dip != "not assessed" else "1 of 7 positions without a call (listed in no_call_positions) (at one end)" if n == "STAR7" else "the engine returned no diplotype", c, c, ".", "5" if n == "SHALLOW" else "40", "20", sub, "30" if c == "prescriptive" else "20", "chrT:7", "7" if star else ".", "PHASE STATEMENT" if n == "STAR5" else ".", "EngineX" if star else ".", "9.9" if star else ".", "STATUS TEXT", "ORIGIN TEXT"])
        rows = [r for r in rows if r[0] not in without]
        path.write_text("\n".join("\t".join(r) for r in [head.split()] + rows) + "\n")
        return path
    engine_table(tmp / "table.tsv")
    (tmp / "rules.tsv").write_text("key\tvalue\nposition_min_depth:prescriptive\t25\nposition_min_depth:other\t20\nsingle_x_min_depth\t13\nposition_caller_verdict\tPASS\nno_caller\tno caller text\n"
                                   "status\tSTATUS TEXT\norigin_note\tORIGIN TEXT\n")
    (tmp / "own.tsv").write_text("key\tvalue\ncommon_allele_above\t0.5\ncounted_min_mapping_quality\t20\ncounted_min_base_quality\t10\ncounted_min_reads\t15\ncounted_max_other_share\t0.10\n")
    P = "entry rsid name chrom pos ref alts reading effect_allele effect_frequency frequency_population frequency_alleles stated_for effect drug population source annotation level note"

    def named(entry, rs, chrom, pos, ref, alts, reading, allele, note="none", frequency="0.5", stated=None):
        given = allele not in ("not stated", "not applicable")
        stated = stated or "|".join([allele, allele * 2] + [allele + b for b in [ref] + alts.split(",") if b != allele])
        return [entry, rs, f"{rs} (name)", chrom, pos, ref, alts, reading, allele] + ([frequency, "folk", "900", stated, "increased risk", "a drug", "people", "ClinPGx", "77", "3"] if given else [allele] * 10) + [note]
    NAMED = [named("ALT1", "rs1", "chrT", 100, "A", "G", "single base", "G"), named("REF1", "rs2", "chrT", 200, "C", "T", "single base", "C"), named("NONE1", "rs3", "chrT", 300, "G", "A", "single base", "not stated", "names none"),
             named("MIX1", "rs4", "chrT", 400, "T", "C", "single base", "C"), named("MIX1", "rs5", "chrT", 500, "T", "C", "single base", "not stated", "names none"), named("LOW1", "rs6", "chrT", 600, "A", "G", "single base", "G"),
             named("BAD1", "rs7", "chrT", 700, "A", "G", "single base", "G"), named("INS1", "rs8", "chrT", 800, "A", "G", "single base", "G"), named("GAP1", "rs9", "chrT", 900, "A", "G", "single base", "G"),
             named("REPEAT1", "rs10", "chrT", 1000, "not applicable", "not applicable", "no caller", "not applicable", "the repeat has no caller"), named("REPEAT1", "rs23", "chrT", 1010, "not applicable", "not applicable", "no caller", "not applicable", "the repeat has no caller"), named("AWAY1", "rs11", "chrT", 1100, "A", "G", "not read", "not applicable", "not where it was said to be"),
             named("ONEX", "rs12", "chrU", 5000, "C", "T", "single base", "T"), named("SHALLOW", "rs13", "chrT", 1300, "A", "G", "single base", "G"), named("HELD1", "rs14", "chrT", 1400, "A", "G", "single base", "G"),
             named("STAR3", "rs15", "chrT", 1500, "A", "G", "engine", "not applicable"), named("PAIR1", "rs40", "chrT", 1600, "A", "G", "engine", "not applicable"),
             named("COUNT1", "rs20", "chrT", 2000, "A", "G", "single base", "G"), named("COUNT2", "rs21", "chrT", 2200, "A", "G", "single base", "G"),
             named("COUNT2", "rs22", "chrT", 2400, "A", "G", "single base", "not stated", "names none"),
             named("COMMON1", "rs16", "chrT", 220, "C", "T", "single base", "C", frequency="0.501"), named("COMMON2", "rs17", "chrT", 230, "C", "T", "single base", "C", frequency="0.8"),
             named("COMMON2", "rs18", "chrT", 1400, "A", "G", "single base", "G"),
             named("OTHER1", "rs31", "chrT", 1400, "A", "G", "single base", "G", stated="GG"), named("OTHER2", "rs32", "chrT", 1400, "A", "G", "single base", "G", frequency="0.8", stated="GG"),
             named("OTHER3", "rs33", "chrT", 1400, "A", "G", "single base", "G", stated="GG"), named("OTHER3", "rs34", "chrT", 100, "A", "G", "single base", "G", stated="GA")]
    COMMON2 = next(r for r in NAMED if r[1] == "rs17")
    COMMON2[-4:] = ["A paper", "not applicable", "not applicable", "none"]
    COMMON2[12] = "not stated"
    (tmp / "named.tsv").write_text("# note\n" + "\n".join("\t".join(map(str, r)) for r in [P.split()] + NAMED) + "\n")
    IMP = [("PAIR1", "intermediate metabolizer", "LESS", "yes", "none"), ("PAIR2", "intermediate metabolizer", "LESS TOO", "yes", "none"), ("PAIR1+PAIR2", "intermediate metabolizer in both genes", "LEAST", "yes", "none"),
           ("STAR3", "normal metabolizer", "AS USUAL", "yes", "none"), ("STAR5", "intermediate metabolizer", "HALF", "yes", "none"), ("STAR5", "poor metabolizer", "TENTH", "yes", "none"), ("STAR9", "intermediate metabolizer", "HALF", "yes", "none"), ("STAR7", "poor metabolizer", "NEVER FOR A MISSING RESULT", "yes", "none"), ("HELD1", "any", "HELD BACK SENTENCE", "no", "it contradicts"),
           ("ALT1", "any", "FORMER SENTENCE", "no", "another stands above it")] + \
        [(n, "any", f"GENERAL {n}", "yes", "none") for n, _c, _h in ENTRIES if n != "HELD1"] + [("OTHER1", "other genotype", "FOR THIS STATE", "yes", "none")]
    MADE_FOR = {"STAR10": "poor function|decreased function", "STAR11": "poor function", "STAR12": "poor function", "STAR13": "poor function", "STAR14": "poor function"}
    SHORT = {("STAR3", "normal metabolizer"): "USUAL", ("MIX1", "any"): "SHORT MIX1", ("COMMON1", "any"): "SHORT COMMON1"}
    (tmp / "imp.tsv").write_text("\n".join("\t".join(r) for r in [("entry", "phenotype", "implication", "short", "basis", "printed", "why", "made_for")] + [(a, b, c, SHORT.get((a, b), "none"), "BASIS " + a, p, w, MADE_FOR.get(a, "none") if b == "any" else "none") for a, b, c, p, w in IMP]) + "\n")
    tsv(tmp / "pending.tsv", "entry allele_class", [["PAIR1", "repeat-class"], ["BARE1", "whole-gene"]])

    def record(chrom, pos, ref, alt, gt, depth, verdict="PASS", af="0.5"):
        return [chrom, pos, ".", ref, alt, 30, verdict, ".", "GT:GQ:DP:AF", f"{gt}:40:{depth}:{af}"]

    def alignment(path, sites):
        """Reads of one base over each site: {(chrom, pos): [(base or None for a deletion, base quality, mapping quality, how many)]}."""
        names, n = ["chrT", "chrU"], 0
        with pysam.AlignmentFile(str(path), "wb", header={"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": c, "LN": 100000} for c in names]}) as out:
            for (chrom, pos), given in sorted(sites.items()):
                for base, quality, mapped, many in given:
                    for _i in range(many):
                        r, n = pysam.AlignedSegment(), n + 1
                        r.query_name, r.reference_id, r.reference_start, r.mapping_quality, r.flag = f"r{n}", names.index(chrom), pos - 4, mapped, 0
                        r.query_sequence = "TTT" + (base or "") + "TTT"
                        r.cigartuples = [(0, 7)] if base else [(0, 3), (2, 1), (0, 3)]
                        r.query_qualities = pysam.qualitystring_to_array(chr(33 + 40) * 3 + (chr(33 + quality) if base else "") + chr(33 + 40) * 3)
                        out.write(r)
        pysam.index(str(path))
        return path
    vcf(tmp / "calls.vcf.gz", [record("chrT", 100, "A", "G", "0|1", 41), record("chrT", 400, "T", "C", "1/1", 33), record("chrT", 500, "T", "C", "0/1", 33), record("chrT", 600, "A", "G", "0/1", 24),
                               record("chrT", 700, "A", "G", "0/1", 40, "LowQual"), record("chrT", 799, "CA", "C", "0/1", 40), record("chrU", 5000, "C", "T", "1/1", 15), record("chrT", 1400, "A", "G", "0/1", 44)], tmp / "c.vcf")
    alignment(tmp / "s.bam", {("chrT", 200): [("C", 30, 60, 38)], ("chrT", 220): [("C", 30, 60, 38)], ("chrT", 230): [("C", 30, 60, 38)], ("chrT", 300): [("G", 30, 60, 36)], ("chrT", 700): [("A", 30, 60, 22), ("G", 30, 60, 18)],
                              ("chrT", 1300): [("A", 30, 60, 40)], ("chrT", 2000): [("A", 30, 60, 19), ("G", 30, 60, 1), (None, 0, 60, 1), ("G", 9, 60, 30), ("G", 30, 19, 30)],
                              ("chrT", 2200): [("A", 30, 60, 18), ("T", 30, 60, 1), (None, 0, 60, 1)], ("chrT", 2400): [("A", 30, 60, 14)]})
    (tmp / "sex.tsv").write_text("sample\tsex\tsex_source\tx_copies\ty_copies\tx_chromosome\ty_chromosome\tx_two_copy_regions_hg38\ty_masked_regions_hg38\tsex_from_depth\tx_to_autosome\ty_to_autosome\t"
                                 "autosomal_reads\tmeasured_on\tstatement\nS\tmale\tdepth\t1\t1\tchrU\tchrV\tchrU:1-150\tchrV:1-100\tmale\t0.5\t0.4\t5000000\ttest\tSTATEMENT\n")

    def answer(position, call):
        return {"sourceDiplotypes": [{"label": "Unknown/Unknown"}], "recommendationDiplotypes": [{"label": "*1/*1", "inferred": True, "phenotypes": ["Normal Function"], "variant": {"dbSnpId": position, "call": call}}]}
    (tmp / "report.json").write_text(json.dumps({"genes": {"STAR7": answer("rs97", "C/C"), "STAR8": answer("rs98", "T/T"), "STAR3": answer("rs96", "G/G"), "ELSEWHERE": answer("rs95", "G/G"),
                                                           "STAR4": {"recommendationDiplotypes": [{"label": "*1/*9", "inferred": False, "phenotypes": ["Indeterminate"]}]}}}))

    def run(tag, extra=(), **other):
        files = dict(table=tmp / "table.tsv", groups=tmp / "groups.tsv", imp=tmp / "imp.tsv", **other) if "table" not in other else dict(groups=tmp / "groups.tsv", imp=tmp / "imp.tsv", **other)
        done = subprocess.run([sys.executable, str(REPO / "bin" / "pgx_entries.py"), "--sample", "S", "--table", str(files["table"]), "--engine-report", str(tmp / "report.json"), "--entries-table", str(tmp / "entries.tsv"), "--named-positions", str(tmp / "named.tsv"),
                               "--drug-groups", str(files["groups"]), "--implications", str(files["imp"]), "--pending-table", str(tmp / "pending.tsv"), "--rules-table", str(tmp / "rules.tsv"),
                               "--entry-rules", str(tmp / "own.tsv"), "--words", str(REPO / "assets" / "pgx_entry_words.tsv"), "--sex-table", str(tmp / "sex.tsv"), "--phased-vcf", str(tmp / "calls.vcf.gz"), "--bam", str(tmp / "s.bam"),
                               "--bcftools", BCFTOOLS, "--out", str(tmp / f"{tag}.tsv"), "--out-positions", str(tmp / f"{tag}.pos.tsv"), *extra], capture_output=True, text=True)
        return done, ({r["entry"]: r for r in table(tmp / f"{tag}.tsv")}, {r["rsid"]: r for r in table(tmp / f"{tag}.pos.tsv")}) if done.returncode == 0 else ({}, {})
    done, (got, pos) = run("one")
    check("the step runs", done.returncode == 0, done.stderr[-500:])
    if got:
        check("a row for every entry, in their order, with groups, status and origin", list(got) == [n for n, _c, _h in ENTRIES] and got["ALT1"]["drug_groups"] == "Two|One"
              and all(r["status"] == "STATUS TEXT" and r["origin_note"] == "ORIGIN TEXT" for r in got.values()))
        check("no cell is empty", all(v for r in list(got.values()) + list(pos.values()) for v in r.values()))
        # 1
        check("1 a variant in bases, with depth, gate and fraction", (pos["rs1"]["state"], pos["rs1"]["genotype"], pos["rs1"]["depth"], pos["rs1"]["min_depth"], pos["rs1"]["allele_fraction"]) == ("variant", "A/G", "41", "20", "0.5"), pos["rs1"])
        check("1 counted bases as reference, in bases, with the source", (pos["rs2"]["state"], pos["rs2"]["genotype"], pos["rs2"]["depth"], pos["rs2"]["min_depth"], pos["rs2"]["read_from"], pos["rs1"]["read_from"]) ==
              ("reference", "C/C", "38", "15", "counted bases", "main call file") and "counted bases: 0 of 38 counted reads" in got["REF1"]["detail"], pos["rs2"])
        check("1 a base and a read of low quality do not count, a deletion does; 2 of 21 are below the share", (pos["rs20"]["counted_reads"], pos["rs20"]["another_base_reads"], pos["rs20"]["state"]) == ("21", "2", "reference"), pos["rs20"])
        check("1 a share of exactly the limit disagrees", (pos["rs21"]["another_base_share"], pos["rs21"]["state"]) == ("0.100", "no call") and "reads disagree: 2 of 20" in pos["rs21"]["reason"]
              and got["COUNT2"]["state"] == "not assessed" and "reads disagree" in got["COUNT2"]["reason"], pos["rs21"])
        check("1 too few reads are no call", pos["rs22"]["state"] == "no call" and "14 reads counted, below 15" in pos["rs22"]["reason"], pos["rs22"])
        for rs, words in (("rs6", "depth 24 below 25"), ("rs7", "verdict LowQual"), ("rs7", "reads disagree: 18 of 40"), ("rs8", "no change of this one base"), ("rs9", "0 reads counted, below 15")):
            check(f"1 {rs}: a no call, with its reason", pos[rs]["state"] == "no call" and words in pos[rs]["reason"] and pos[rs]["genotype"] == ".", pos[rs])
        check("1 a position of the engine is not read here", "rs15" not in pos)
        # 2
        check("2 the allele that carries the effect: a finding, with what is stated and for which genotypes", got["ALT1"]["state"] == "finding" and got["ALT1"]["result"] == "rs1 A/G" and "heterozygous for G" in got["ALT1"]["detail"]
              and "annotation 77, level 3" in got["ALT1"]["detail"] and "stated for G, GG, GA" in got["ALT1"]["detail"], got["ALT1"]["detail"])
        check("2 it can be the reference base", got["REF1"]["state"] == "finding" and "homozygous for C" in got["REF1"]["detail"], got["REF1"]["detail"])
        check("2 without a stated allele the genotype is shown and nothing is counted", got["NONE1"]["state"] == "not assessed" and got["NONE1"]["result"] == "rs3 G/G" and "effect allele" in got["NONE1"]["reason"], got["NONE1"])
        check("2 of two positions the stated one decides, both are shown", got["MIX1"]["state"] == "finding" and got["MIX1"]["result"] == "rs4 C/C; rs5 T/C" and "rs5 (name) T/C: effect allele not stated" in got["MIX1"]["detail"], got["MIX1"])
        check("2 the common allele: genotype and meaning, no finding", (got["COMMON1"]["state"], got["COMMON1"]["result"], got["COMMON1"]["meaning"]) == ("common allele", "rs16 C/C (the common allele)", "GENERAL COMMON1")
              and "the common allele (frequency 0.501, folk): no finding is counted" in got["COMMON1"]["detail"] and (pos["rs16"]["common"], pos["rs2"]["common"]) == ("yes", "no"), got["COMMON1"])
        check("2 beside a common one the other allele counts, and stands first", got["COMMON2"]["state"] == "finding" and got["COMMON2"]["result"] == "rs17 C/C (the common allele); rs18 A/G" and got["COMMON2"]["detail"].startswith("rs18")
              and "A paper: increased risk, a drug (people) (counted bases" in got["COMMON2"]["detail"], got["COMMON2"]["detail"])
        check("2 a genotype the source does not state: shown with its state, no finding; also for the common allele", all((got[n]["state"], got[n]["result"]) == ("other genotype", f"{rs} A/G") and "stated for GG: this genotype is another one, no finding is counted" in got[n]["detail"]
              and pos[rs]["genotype_stated"] == "no" and pos[rs]["copies_of_effect_allele"] == "1" for n, rs in (("OTHER1", "rs31"), ("OTHER2", "rs32"))), (got["OTHER1"], got["OTHER2"]))
        check("2 beside it a stated genotype counts, in any order of its bases, and stands first", got["OTHER3"]["state"] == "finding" and got["OTHER3"]["detail"].startswith("rs34") and pos["rs34"]["genotype_stated"] == "yes", got["OTHER3"])
        check("2 where the source names no genotypes the allele alone decides", pos["rs17"]["genotype_stated"] == ".", pos["rs17"])
        # 3, 4
        check("3 a phenotype other than normal is a finding, a normal one is none", [got[n]["state"] for n in ("PAIR1", "STAR3", "STAR4", "STAR5")] == ["finding", "no variant", "finding", "finding"] and got["PAIR1"]["result"] == "*1/*3"
              and got["PAIR1"]["read_by"] == "EngineX 9.9" and "repeat-class: no caller yet. Not a negative result." in got["PAIR1"]["detail"], got["PAIR1"])
        check("4 two entries with the phenotype take the row of both, a possible one too", (got["PAIR1"]["meaning"], got["PAIR2"]["meaning"]) == ("LEAST for the alleles read. Not read: repeat-class.", "LEAST"), (got["PAIR1"]["meaning"], got["PAIR2"]["meaning"]))
        check("4 the row of the phenotype, and what holds in general beside it", (got["STAR3"]["meaning"], got["STAR3"]["meaning_general"], got["STAR3"]["meaning_basis"]) == ("AS USUAL", ".", "BASIS STAR3"), got["STAR3"])
        check("4 a prescriptive phenotype without a row: no sentence is held, and never the general one", got["STAR6"]["state"] == "finding" and got["STAR6"]["meaning"] == "No sentence is held for this phenotype." and got["STAR6"]["meaning_general"] == ".", got["STAR6"])
        check("4 the same for one of several open phenotypes", "If intermediate metabolizer: HALF If rapid metabolizer: No sentence is held for this phenotype." in got["STAR9"]["meaning"] and "GENERAL" not in " ".join(got["STAR9"].values()), got["STAR9"])
        check("5 not assessed: no word of what a result would mean, for every entry; the established test for a prescriptive one", all(
              r["meaning"] == "Not assessed: no statement is possible from this test." + (" Use an established test before the drug is given." if r["reporting_class"] == "prescriptive" else "")
              and r["meaning_general"] == "." for r in got.values() if r["state"] == "not assessed") and {"STAR7", "STAR8", "LOW1", "GAP1"} <= {n for n, r in got.items() if r["state"] == "not assessed"},
              [(r["entry"], r["meaning"]) for r in got.values() if r["state"] == "not assessed"])
        check("5 a reason names no column of the table it comes from; another bracket stays", got["STAR7"]["reason"] == "1 of 7 positions without a call (at one end)", got["STAR7"]["reason"])
        check("5 the engine's own answer for one position stands in the detail as a fact; the entry stays not assessed",
              [got["STAR8"][c] for c in ("state", "result", "result_short", "result_finding", "reason", "detail", "meaning")] ==
              ["not assessed", "not assessed", "not assessed", ".", "no star allele assigned, because the combination on one copy is in no table",
               "The engine's own answer for one position, rs98 T/T: Normal Function.", "Not assessed: no statement is possible from this test."], got["STAR8"])
        check("5 it is not said where a position lacks a call, nor of an entry with a diplotype", not any("own answer" in got[n]["detail"] or "no star allele" in got[n]["reason"] for n in got if n != "STAR8"))
        check("5 the reason is the one the table of the engine writes", f'"{NO_DIPLOTYPE}"' in (REPO / "bin" / "pgx_table.py").read_text())
        check("4 an indeterminate phenotype gets no dosing sentence", "no dosing sentence" in got["STAR4"]["meaning"] and got["STAR4"]["meaning_general"] == ".", got["STAR4"])
        check("4 several open phenotypes are written out with the phase, unranked", got["STAR5"]["meaning"].startswith("If intermediate metabolizer: HALF If poor metabolizer: TENTH") and "PHASE STATEMENT" in got["STAR5"]["detail"], got["STAR5"])
        check("4 the row any for an entry without a phenotype", got["ALT1"]["meaning"] == "GENERAL ALT1" and got["ALT1"]["meaning_general"] == ".")
        # a sentence made for named genotypes is the meaning only of a patient who has one
        elsewhere, none_found = "An effect is reported for other genotypes, not for this one.", "No allele with a changed function was found."
        check("4 an engine entry: the general sentence is the meaning of a phenotype it is made for alone", (got["STAR10"]["meaning"], got["STAR10"]["meaning_general"], got["STAR10"]["meaning_short"]) == ("GENERAL STAR10", ".", "GENERAL STAR10"), got["STAR10"])
        check("4 with another phenotype the meaning says so, in the table and in the final report, and the sentence stands as general", (got["STAR11"]["state"], got["STAR11"]["meaning"], got["STAR11"]["meaning_short"], got["STAR11"]["meaning_general"]) == ("finding", elsewhere, elsewhere, "GENERAL STAR11"), got["STAR11"])
        check("4 with a normal one no allele was found", (got["STAR12"]["meaning"], got["STAR12"]["meaning_short"], got["STAR12"]["meaning_general"]) == (none_found, none_found, "GENERAL STAR12"), got["STAR12"])
        check("4 with an indeterminate one there is no sentence at all", "GENERAL" not in " ".join(got["STAR13"].values()) and elsewhere not in got["STAR13"]["meaning"], got["STAR13"])
        check("4 of two open phenotypes each has what holds for it", f"If poor function: GENERAL STAR14 If increased function: {elsewhere}" in got["STAR14"]["meaning"] and got["STAR14"]["meaning_general"] == ".", got["STAR14"])
        check("4 read at named positions: another genotype never gets the sentence as its meaning; a row for the state stands", all(got[n]["meaning"] == elsewhere and got[n]["meaning_short"] == elsewhere and got[n]["meaning_general"] == f"GENERAL {n}" for n in ("OTHER2",))
              and got["OTHER1"]["meaning"] == "FOR THIS STATE" and got["OTHER1"]["meaning_general"] == "GENERAL OTHER1", (got["OTHER1"], got["OTHER2"]))
        check("4 every row: a general sentence is the meaning only beside a finding, a common allele or a phenotype it is made for", all(f"GENERAL {n}" not in r["meaning"] and f"GENERAL {n}" not in r["meaning_short"] or r["state"] in ("finding", "common allele") for n, r in got.items())
              and any(r["state"] == "other genotype" for r in got.values()), [(n, r["state"], r["meaning"]) for n, r in got.items() if f"GENERAL {n}" in r["meaning"]])
        check("4 a sentence that is held back is not printed, and the row says so", "HELD BACK SENTENCE" not in " ".join(got["HELD1"].values()) and "holds this one back" in got["HELD1"]["meaning"] and got["HELD1"]["state"] == "finding", got["HELD1"])
        check("4 a former sentence never hides the one that stands", "FORMER SENTENCE" not in " ".join(got["ALT1"].values()))
        # 5
        for name, words in (("REPEAT1", "the repeat has no caller"), ("AWAY1", "not where it was said to be"), ("BARE1", "whole-gene: no caller yet"), ("GAP1", "0 reads counted, below 15"), ("LOW1", "depth 24 below 25"), ("SHALLOW", "mean depth over the gene interval 5 below 20")):
            check(f"5 {name}: not assessed, with its reason", got[name]["state"] == "not assessed" and words in got[name]["reason"] and "no variant" not in " ".join((got[name]["state"], got[name]["result"], got[name]["detail"])), got[name])
        lost = [r for r in got.values() if r["state"] == "not assessed"]
        check("5 each reason once: no sentence of the reason in the detail, none twice", all(len(s) == len(set(s)) and not any(x in r["detail"] for x in s) for r in lost for s in [
            [x.strip(".") for x in r["reason"].split(". ") if x.strip(".") != "Not a negative result"]]), [(r["reason"], r["detail"]) for r in lost])
        check("5 positions with one reason share its sentence", got["REPEAT1"]["reason"] == "rs10 (name), rs23 (name): the repeat has no caller. Not a negative result." and got["REPEAT1"]["detail"] == ".", got["REPEAT1"])
        check("5 no caller is never negative", all("Not a negative result" in got[n]["reason"] for n in ("REPEAT1", "BARE1")))
        # 6
        check("6 one copy: one allele at the gate of the single X", (pos["rs12"]["genotype"], pos["rs12"]["min_depth"], pos["rs12"]["copies"]) == ("T", "13", "1") and "one copy for T" in got["ONEX"]["detail"] and got["ONEX"]["state"] == "finding", (pos["rs12"], got["ONEX"]["detail"]))
    _d, (one, _p) = run("alone", table=engine_table(tmp / "t2.tsv", dict(calls, PAIR2=("*1/*1", "Normal Metabolizer"))))
    check("4 the row of both needs both", one and one["PAIR1"]["meaning"].startswith("LESS for") and one["PAIR2"]["state"] == "no variant", one.get("PAIR1"))
    _d, (low, _p) = run("low", table=engine_table(tmp / "t3.tsv", dict(calls, PAIR1=("not assessed", "not assessed")), sub="15"))
    check("5 a sub-panel below its gate: no position is counted; the engine's own reason stands", low and low["ALT1"]["state"] == "not assessed" and "sub-panel 15 below 20" in low["ALT1"]["reason"] and low["PAIR1"]["reason"] == NO_DIPLOTYPE, low.get("ALT1"))
    # 10
    if got:
        short = {n: (r["result_short"], r["result_finding"], r["meaning_short"]) for n, r in got.items()}
        check("10 the engine: genotype and phenotype in plain words, the short sentence", short["STAR3"] == ("*1/*1, normal metaboliser", ".", "USUAL"), short["STAR3"])
        check("10 a named position: the effect its source reports, in plain words, with whom", short["REF1"] == ("rs2 C/C", "rs2 C/C", "Reported with a higher risk (people)."), short["REF1"])
        check("10 a finding with a sentence of the laboratory takes it", short["MIX1"] == ("rs4 C/C; rs5 T/C", "rs4 C/C", "SHORT MIX1"), short["MIX1"])
        check("10 the summary names the position with a finding alone, the table every one", short["COMMON2"][:2] == ("rs17 C/C; rs18 A/G", "rs18 A/G"), short["COMMON2"])
        check("10 a sentence for a finding stands beside no other state; a row for the state does", short["COMMON1"][1:] == (".", "Only an allele most people carry: no finding.") and short["OTHER1"][2] == "FOR THIS STATE"
              and "other genotypes" in short["OTHER2"][2], (short["COMMON1"], short["OTHER1"], short["OTHER2"]))
        check("10 not assessed: what was read, and no statement; the established test for a prescriptive one", short["NONE1"] == ("rs3 G/G", ".", "Read, but no source states which allele has an effect.")
              and short["GAP1"] == ("not assessed", ".", "No statement is possible from this test.") and short["LOW1"][2] == "Use an established test before the drug is given.", (short["NONE1"], short["GAP1"], short["LOW1"]))
        check("10 no source, count or level of an annotation in short", not any(w in " ".join(v) for v in short.values() for w in ("annotation", "level", "counted", "ClinPGx", "A paper", "PASS")), short)
        check("10 a class of alleles that was not read is named in both sentences", all("for the alleles read. Not read: repeat-class." in got["PAIR1"][c] for c in ("meaning", "meaning_short")), got["PAIR1"])
    own = (tmp / "own.tsv").read_text()
    (tmp / "own2.tsv").write_text(own + "class_read_at repeat-class\trs40\n")
    _d, (full, _p) = run("full", extra=("--entry-rules", str(tmp / "own2.tsv")))
    check("11 a class the engine reads at a position with a call: nothing is missing, nothing is said", full and full["PAIR1"]["meaning"] == "LEAST" and "repeat-class" not in " ".join(full["PAIR1"].values()), full.get("PAIR1"))
    t5 = engine_table(tmp / "t5.tsv")
    t5.write_text(t5.read_text().replace("chrT:7", "rs40 (chrT:1600)", 1))
    _d, (lost_, _p) = run("lost", table=t5, extra=("--entry-rules", str(tmp / "own2.tsv")))
    check("11 without a call there the class is named", lost_ and "Not read: repeat-class." in lost_["PAIR1"]["meaning"] and "repeat-class: no caller yet" in lost_["PAIR1"]["detail"], lost_.get("PAIR1"))
    for tag, line, words in (("position", "class_read_at repeat-class\trs15", "no position the engine reads for PAIR1"), ("class", "class_read_at other\trs40", "no such class")):
        (tmp / "own3.tsv").write_text(own + line + "\n")
        done, _g = run(f"bad_{tag}", extra=("--entry-rules", str(tmp / "own3.tsv")))
        check(f"11 a rule for another {tag} stops the step", done.returncode == 1 and words in done.stderr, done.stderr)
    # 7
    done, _g = run("miss", table=engine_table(tmp / "t4.tsv", without=("ALT1",)))
    check("7 an entry without a row stops the step, by name", done.returncode == 1 and "ALT1" in done.stderr, done.stderr)
    tsv(tmp / "g2.tsv", "entry drug_groups", [[n, "One"] for n, _c, _h in ENTRIES if n != "REF1"])
    done, _g = run("miss2", table=tmp / "table.tsv") if False else (subprocess.run([sys.executable, str(REPO / "bin" / "pgx_entries.py"), "--sample", "S", "--table", str(tmp / "table.tsv"), "--engine-report", str(tmp / "report.json"), "--entries-table", str(tmp / "entries.tsv"),
        "--named-positions", str(tmp / "named.tsv"), "--drug-groups", str(tmp / "g2.tsv"), "--implications", str(tmp / "imp.tsv"), "--pending-table", str(tmp / "pending.tsv"), "--rules-table", str(tmp / "rules.tsv"),
        "--entry-rules", str(tmp / "own.tsv"), "--words", str(REPO / "assets" / "pgx_entry_words.tsv"), "--sex-table", str(tmp / "sex.tsv"), "--phased-vcf", str(tmp / "calls.vcf.gz"), "--bam", str(tmp / "s.bam"), "--out", str(tmp / "x"), "--out-positions", str(tmp / "y")],
        capture_output=True, text=True), None)
    check("7 an entry without a group of drugs stops it too", done.returncode == 1 and "REF1" in done.stderr, done.stderr)

    def corrected(tag, *row):
        path = tsv(tmp / f"{tag}.corrections.tsv", "entry column design text why", [row])
        return run(tag, extra=("--corrections", str(path)))
    done, (got, _p) = corrected("right", "ALT1", "evidence", "ev", "BETTER WORDS", "decided")
    check("7 a corrected word stands in place of that of the panel, in its cell alone", done.returncode == 0 and got["ALT1"]["evidence"] == "BETTER WORDS" and got["ALT1"]["key_variants"] == "kv"
          and got["REF1"]["evidence"] == "ev", done.stderr)
    for tag, row, words in (("moved", ("ALT1", "evidence", "other words", "x", "decided"), "no longer says"), ("column", ("ALT1", "drug_class", "a drug", "x", "decided"), "not one of"),
                            ("nobody", ("NOBODY", "evidence", "ev", "x", "decided"), "no such entry")):
        done, _g = corrected(tag, *row)
        check(f"7 a correction that does not fit ({tag}) stops the step", done.returncode == 1 and words in done.stderr, done.stderr)

# ---- 8
def spdi(position, ref, inserted):
    return {"allele": {"spdi": {"position": position, "deleted_sequence": ref, "inserted_sequence": inserted}}}


SNP = {"primary_snapshot_data": {"placements_with_allele": [{"seq_id": "NC_000004.12", "placement_annot": {"seq_id_traits_by_assembly": [{"assembly_name": "GRCh38.p14", "is_chromosome": True}]},
                                                            "alleles": [spdi(99, "A", "A"), spdi(99, "A", "G"), spdi(99, "A", "T")]}]}}


def study(here, against, linked=True):
    return {"alleleGenotype": here, "comparison": against, "isAssociated": linked}


def annotation(studies, texts, level="3", drug="made-up drug"):
    return {"status": "success", "data": [{"id": 5, "levelOfEvidence": {"term": level}, "relatedChemicals": [{"name": drug}], "variantAnnotations": studies,
                                          "allelePhenotypes": [{"allele": a, "phenotype": t} for a, t in texts.items()]}]}


LINK = annotation([study("GG", "AA + AG"), study("G", "A", False)], {"AA": "may have a decreased risk", "AG": "may have a decreased risk", "GG": "may have an increased risk"})
NOLINK = annotation([study("G", "A", False)], {g: "there is no significant association between them" for g in ("AA", "AG", "GG")})
ENTRY = {"drug_class": "another drug; made-up drug"}
ROW = dict(reading="single base", chrom="chr4", pos="100", ref="A", alts="G,T", effect_allele="G", stated_for="GG", effect="increased risk", source="ClinPGx", annotation="5", level="3")
check("8 a row that agrees", held.check_row(ROW, ENTRY, SNP, LINK) == [], held.check_row(ROW, ENTRY, SNP, LINK))
for name, change, words in (("a place", dict(pos="101"), "dbSNP has chr4:100"), ("a base", dict(ref="C"), "dbSNP has A>G,T"), ("a level", dict(level="2A"), "the annotation has 3"), ("the allele it does not name", dict(effect_allele="A", stated_for="AA"), "names A"),
                            ("a genotype it says the opposite of", dict(stated_for="AG|GG"), "does not give AG"), ("an annotation there is not", dict(annotation="6"), "no annotation 6"),
                            ("no allele where it finds an effect", dict(effect_allele="not stated"), "finds an effect")):
    said = held.check_row(dict(ROW, **change), ENTRY, SNP, LINK)
    check(f"8 {name} is named", any(words in s for s in said), said)
check("8 an annotation for another drug is refused", any("no drug of the entry" in s for s in held.check_row(ROW, {"drug_class": "another drug"}, SNP, LINK)))
check("8 no significant association: no allele is stated", held.check_row(dict(ROW, effect_allele="not stated"), ENTRY, SNP, NOLINK) == [] and held.check_row(ROW, ENTRY, SNP, NOLINK) != [])
check("8 an annotation that is there and is not named", any("ClinPGx has 5" in s for s in held.check_row(dict(ROW, annotation="not stated", effect_allele="not stated"), ENTRY, SNP, LINK)))

RULES = {"frequency_population": "South Asian", "frequency_min_alleles": "200", "frequency_population_else": "all populations"}


def seen(south, every):
    return {"results": {"1@1": {"counts": {"P": {"allele_counts": {held.POPULATIONS["South Asian"]: south, held.POPULATIONS["all populations"]: every}}}}}}


SAID = dict(effect_allele="G", effect_frequency="0.250", frequency_population="South Asian", frequency_alleles="200")
check("8 the frequency of the first population where it rests on enough alleles", held.check_frequency(SAID, seen({"A": 150, "G": 50}, {"A": 100, "G": 900}), RULES) == [])
check("8 else that of all", held.check_frequency(SAID, seen({"A": 149, "G": 50}, {"A": 100, "G": 900}), RULES) == ["frequency 0.250, South Asian, 200; by the rules 0.900, all populations, 1000"])
check("8 none at all is named", held.check_frequency(SAID, {}, RULES) == ["dbSNP has no frequency of it"])
PAPER = dict(ROW, source="A paper", annotation="not applicable", level="not applicable")
check("8 a row from a publication: place, bases and allele are held", held.check_row(PAPER, ENTRY, SNP, LINK) == [] and held.check_row(dict(PAPER, effect_allele="C"), ENTRY, SNP, LINK) != []
      and held.check_row(dict(PAPER, annotation="5"), ENTRY, SNP, LINK) != [])

# ---- 9
A = REPO / "assets"
entries = [r["symbol"] for r in table(A / "aWGS_AL_v2_pgx_entries.tsv")]
rows, groups, meanings = table(A / "pgx_named_positions.tsv"), {r["entry"]: r["drug_groups"].split("|") for r in table(A / "pgx_drug_groups.tsv")}, table(A / "pgx_implications.tsv")
order = [r["group"] for r in table(A / "report_drug_groups.tsv")]
check("9 every entry of the panel has its groups, and every group its place", sorted(groups) == sorted(entries) and {g for v in groups.values() for g in v} == set(order))
check("9 every entry has a meaning for every result", {r["entry"] for r in meanings if r["phenotype"] == "any"} == set(entries))
check("9 every position belongs to an entry, once", {r["entry"] for r in rows} <= set(entries) and len({(r["entry"], r["rsid"]) for r in rows}) == len(rows))
check("9 an allele has its annotation, its level and its genotypes; a row without one says why", all(
    (r["source"] not in ("ClinPGx", "not applicable") and r["annotation"] == "not applicable") or (r["annotation"].isdigit() and r["level"] and set(r["effect_allele"]) <= set("".join(r["stated_for"].split("|")))) if len(r["effect_allele"]) == 1 else r["reading"] == "engine" or r["note"] != "none" for r in rows))
check("9 the allele is a base of the position; for some it is the reference base", all(r["effect_allele"] in [r["ref"]] + r["alts"].split(",") for r in rows if len(r["effect_allele"]) == 1)
      and any(r["effect_allele"] == r["ref"] for r in rows))
OWN = {r["key"]: r["value"] for r in table(A / "pgx_entry_rules.tsv")}
check("9 a frequency of the first population rests on enough alleles", all(r["frequency_population"] == OWN["frequency_population_else"] or int(r["frequency_alleles"]) >= int(OWN["frequency_min_alleles"])
                                                                          for r in rows if len(r["effect_allele"]) == 1))
check("9 one printed sentence for each phenotype of an entry", len({(r["entry"], r["phenotype"]) for r in meanings if r["printed"] == "yes"}) == sum(r["printed"] == "yes" for r in meanings))
check("9 a sentence that is held back says why", all((r["printed"] == "yes") == (r["why"] == "none") for r in meanings) and any(r["printed"] == "no" for r in meanings))
check("9 no phase or class is decided here: the words say so", all(k in {r["key"] for r in table(A / "pgx_entry_words.tsv")} for k in ("finding", "no_variant", "not_assessed", "indeterminate_meaning", "withheld_meaning")))
design, fixes = {r["symbol"]: r for r in table(A / "aWGS_AL_v2_pgx_entries.tsv")}, table(A / "pgx_entry_corrections.tsv")
check("9 every correction replaces what the panel's table says, and says why", all(design[r["entry"]][r["column"]] == r["design"] != r["text"] and r["why"] for r in fixes), fixes)
# Every phenotype the engine can give for a prescriptive entry, and what the report says of it.
import list_engine_phenotypes as listed  # noqa: E402
entry_words, engine = {r["key"]: r["value"] for r in table(A / "pgx_entry_words.tsv")}, table(A / "pgx_engine_phenotypes.tsv")
in_force = listed.prescriptive(table(A / "aWGS_AL_v2_pgx_entries.tsv"), table(A / "pgx_reporting_overrides.tsv"))
check("9 the phenotypes of every prescriptive entry are listed, of the engine the pipeline is pinned to", in_force and {r["entry"] for r in engine} == set(in_force)
      and {r["engine_version"] for r in engine} == {ln.split("'")[1] for ln in (REPO / "nextflow.config").read_text().splitlines() if ln.split("=")[0].strip() == "pharmcat_version"}, in_force)
check("9 what is said of each is what the table of the sentences holds", all(r["sentence"] == listed.sentence_of(r["entry"], r["phenotype"], meanings, entry_words) for r in engine))
# A general sentence of an entry the engine reads is made for some phenotypes, and says which: every such entry of the panel.
at_positions = {r["entry"] for r in rows if r["reading"] == "single base"}
by_engine = {r["entry"] for r in rows if r["reading"] == "engine"} - at_positions - set(in_force)
general = {r["entry"]: r["made_for"] for r in meanings if r["phenotype"] == "any" and r["printed"] == "yes"}
check("9 an entry of the engine that is not prescriptive says which phenotypes its general sentence is made for, in lower case", by_engine and all(general[e] != "none" and general[e] == general[e].lower() for e in by_engine), {e: general[e] for e in by_engine})
check("9 no other row says it: a position has its genotypes, a prescriptive entry never takes the general sentence", {e for e, m in general.items() if m != "none"} == by_engine
      and all(r["made_for"] == "none" for r in meanings if r["phenotype"] != "any"), sorted(e for e, m in general.items() if m != "none"))
check("9 every position with an allele states the genotypes it is made for, or its source names none", all(r["stated_for"] and (r["stated_for"] != "not stated" or r["source"] != "ClinPGx") for r in rows if len(r["effect_allele"]) == 1),
      [r["rsid"] for r in rows if len(r["effect_allele"]) == 1 and r["stated_for"] == "not stated"])
print("phenotypes without a sentence of their own: " + ("; ".join(f"{r['entry']} {r['phenotype']}" for r in engine if r["sentence"] == "none held") or "none"))
print(f"test_pgx_entries: {passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
