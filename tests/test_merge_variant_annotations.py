#!/usr/bin/env python3
"""
test_merge_variant_annotations.py

Tests bin/merge_variant_annotations.py, which merges the callers' fields,
VEP, ANNOVAR and CAVA of the same records into the annotated small-variant
table, and the two modules of the step (VEP with the targeted pipeline's
options; the merge).

The records, callers, sources, transcripts and genes are made up. The
rules, severity and column tables are the repository's. No patient data.

The consequence of a record
---------------------------
  1. a MANE Select transcript             its consequence is reported even
                                          when another transcript's is more
                                          severe and carries VEP's pick
  2. no MANE Select transcript            the most severe; among equals the
                                          one VEP picks; among equals the
                                          first; a term that is not in the
                                          severity table ranks last
  3. the column of all transcripts        one entry per transcript with its
                                          flags; a consequence that is not
                                          on a transcript is left out;
                                          separators inside values replaced
The callers
-----------
  4. counts from one caller               the calling caller with the most
                                          alternate reads; the first of the
                                          callers table among equals; the
                                          fraction from reads and depth
                                          when the caller gives none
  5. callers, verdicts, spread            only callers whose record is a
                                          call are counted and named; a
                                          record no caller calls has no
                                          counts
  6. the notes of joined records          joined record and component, in
                                          the targeted pipeline's form
ANNOVAR and the exact-allele sources
------------------------------------
  7. COSMIC identifier                    ANNOVAR's cell when it is an
                                          identifier; else those of VEP's
                                          existing variation; else none
  8. ClinVar                              from the source joined by exact
                                          allele; ANNOVAR's beside it
  9. dbSNP identifier, gene, consequence  ANNOVAR's identifier; VEP's
                                          existing variation when ANNOVAR
                                          has no row; ANNOVAR's gene and
                                          consequence only when VEP gave
                                          none
 10. population columns                   highest single population and its
                                          name; listed, absent, fails its
                                          filter, not looked up
CAVA
----
 11. which transcript's description       that of VEP's MANE Select, else
                                          of VEP's transcript, else the
                                          first
 12. several transcripts in one record    split by transcript, also where
                                          the separator stands inside a
                                          description; an unexpected shape
                                          keeps the whole string
 13. the comparison of the protein change MATCH, DIFFER, NA
The table
---------
 14. columns                              the targeted pipeline's 41 in its
                                          order, then this pipeline's own
                                          with the two groups written out
 15. rows                                 one per record in the order of
                                          the call file; no empty cell; the
                                          head lines
 16. what stops the script                no VEP annotation; a column of
                                          ANNOVAR named in the rules is not
                                          there; CAVA lacks a record; the
                                          ClinVar field is not in the call
                                          file
The modules and the parameter
-----------------------------
 17. the VEP step                         the targeted pipeline's options;
                                          the transcript filter, the merged
                                          cache and the given reference;
                                          not VEP's --pick; records in and
                                          out compared; a stub
 18. the merge step                       calls the script, names the
                                          script it imports, compares rows
                                          with records, has a stub
"""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "bin" / "merge_variant_annotations.py"
ASSETS = REPO / "assets"
MODULES = REPO / "modules" / "local"
CONFIG = REPO / "nextflow.config"
PY = os.environ.get("PYTHON", sys.executable)

sys.path.insert(0, str(REPO / "bin"))
from small_variant_assets import Columns  # noqa: E402
import merge_variant_annotations as merge_script  # noqa: E402

PASSES = 0
FAILURES = []

CALLERS = ["# constructed callers", "caller\tprefix\taf_tag\tnot_a_call",
           "CallerA\tca\tAF\tRefCall", "CallerB\tcb\tAF\tRefCall", "CallerC\tcc\tVAF\tRefCall"]
SOURCES = ["# constructed sources",
           "source\tprefix\tsite_columns\tfields\tpresent_by\tpopulation_fields\tgroup\tmember",
           "SetG\tpg\tFILTER\tAF,AF_one,AF_two\tFILTER\tAF_one,AF_two\tPopSet\tgenomes",
           "SetE\tpe\tFILTER\tAF,AF_one\tFILTER\tAF_one\tPopSet\texomes",
           "SetC\tclinvar\tID\tCLNSIG\tID\t\t\t"]
CSQ = ["Allele", "Consequence", "IMPACT", "SYMBOL", "Feature_type", "Feature", "BIOTYPE", "EXON",
       "INTRON", "HGVSc", "HGVSp", "Protein_position", "Amino_acids", "Existing_variation",
       "PICK", "CANONICAL", "MANE_SELECT", "MANE_PLUS_CLINICAL", "SIFT", "PolyPhen", "HGVSg",
       "AF", "gnomADe_AF", "gnomADg_AF", "MAX_AF", "MAX_AF_POPS"]
INFO_IDS = (["CALLERS", "CALLED_BY", "N_CALLED"]
            + ["%s_%s" % (p, f) for p in ("ca", "cb", "cc")
               for f in ("FILTER", "QUAL", "GT", "DP", "ALT", "AF")]
            + ["MNV_OF", "MNV_EVIDENCE", "MNV_READS", "MNV_PARENT",
               "pg_FILTER", "pg_AF", "pg_AF_one", "pg_AF_two", "pg_COVERED",
               "pe_FILTER", "pe_AF", "pe_AF_one", "pe_COVERED", "clinvar_ID", "clinvar_CLNSIG"])
ANNOVAR_COLUMNS = ["chrom", "pos", "ref", "alt", "annovar_Chr", "annovar_Start", "annovar_End",
                   "annovar_Ref", "annovar_Alt", "Func.refGene", "Gene.refGene",
                   "ExonicFunc.refGene", "cosmic103", "CLNSIG", "avsnp150"]


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def block(**values):
    values.setdefault("Feature_type", "Transcript")
    return "|".join(str(values.get(name, "")) for name in CSQ)


def caller(prefix, verdict="PASS", depth=40, reads=10, fraction=0.25):
    return ["%s_FILTER=%s" % (prefix, verdict), "%s_QUAL=30" % prefix, "%s_GT=0/1" % prefix,
            "%s_DP=%s" % (prefix, depth), "%s_ALT=%s" % (prefix, reads),
            "%s_AF=%s" % (prefix, fraction)]


def called(present, calling):
    return ["CALLERS=" + ",".join(present), "CALLED_BY=" + (",".join(calling) or "."),
            "N_CALLED=%d" % len(calling)]


ONE = called(["CallerA"], ["CallerA"]) + caller("ca")

RECORDS = [
    # 1: MANE Select wins over a more severe consequence with VEP's pick
    dict(pos=100, ref="A", alt="G",
         info=ONE + ["pg_FILTER=PASS", "pg_AF=0.3", "pg_AF_one=0.2", "pg_AF_two=0.5",
                     "pg_COVERED", "pe_COVERED", "clinvar_ID=77", "clinvar_CLNSIG=Benign"],
         csq=[block(Consequence="missense_variant", IMPACT="MODERATE", SYMBOL="GENEB",
                    Feature="TX1", BIOTYPE="protein_coding", HGVSc="TX1.1:c.9A>G",
                    HGVSp="TP1.1:p.Lys3Arg", PICK="1"),
              block(Consequence="synonymous_variant", IMPACT="LOW", SYMBOL="GENEA",
                    Feature="TX2", BIOTYPE="protein_coding", EXON="2/9", HGVSc="TX2.4:c.5A>G",
                    HGVSp="TP2.1:p.Lys2%3D", Protein_position="2", Amino_acids="K",
                    Existing_variation="rs1&COSV222", CANONICAL="YES", MANE_SELECT="NM_900001.1",
                    SIFT="tolerated(1)", PolyPhen="benign(0)", HGVSg="chrT:g.100A>G",
                    AF="0.1", gnomADe_AF="0.2", gnomADg_AF="0.3", MAX_AF="0.4",
                    MAX_AF_POPS="gnomADe_XYZ&XYZ")],
         annovar=["exonic", "GENEA", "synonymous SNV", "COSV111", "Likely_benign", "rs10"],
         cava=["CAVA_TRANSCRIPT=NM_900002.1:NM_900001.2", "CAVA_GENE=GENEB:GENEA",
               "CAVA_CSN=c.1A>G_p.Met1Val:c.5A>G_p.Lys2%3D",
               "CAVA_CLASS=NSY:SY", "CAVA_SO=missense_variant:synonymous_variant",
               "CAVA_IMPACT=2:3", "CAVA_ALTANN=.:.",
               "CAVA_HGVSc=NC_900000.1(NM_900002.1):c.1A>G:NC_900000.1(NM_900001.2):c.5A>G",
               "CAVA_HGVSp=NP_900002.1:p.(Met1Val):NP_900001.1:p.(Lys2%3D)",
               "CAVA_HGVSg=NC_900000.1:g.100A>G:NC_900000.1:g.100A>G"]),
    # 2: no MANE; equal severity, VEP's pick decides; COSMIC from VEP
    dict(pos=200, ref="C", alt="T",
         info=ONE + ["pg_COVERED", "pe_COVERED"],
         csq=[block(Consequence="intron_variant", IMPACT="MODIFIER", SYMBOL="GENEA", Feature="TX3"),
              block(Consequence="missense_variant&splice_region_variant", IMPACT="MODERATE",
                    SYMBOL="GENEA", Feature="TX4", HGVSp="TP4.1:p.Arg10Gln"),
              block(Consequence="missense_variant", IMPACT="MODERATE", SYMBOL="GENEA",
                    Feature="TX5", HGVSp="TP5.1:p.Arg10Trp", PICK="1",
                    Existing_variation="rs2&COSV222&COSM33")],
         annovar=["exonic", "GENEA", "nonsynonymous SNV", "3", ".", "."],
         cava=["CAVA_TRANSCRIPT=NM_900003.1", "CAVA_CSN=c.29G>A_p.Arg10Gln", "CAVA_CLASS=NSY",
               "CAVA_SO=missense_variant", "CAVA_IMPACT=2", "CAVA_ALTANN=.",
               "CAVA_HGVSc=NC_900000.1(NM_900003.1):c.29G>A", "CAVA_HGVSp=NP_900003.1:p.(Arg10Gln)"]),
    # 3: no MANE, no pick among equals: the first; an unlisted term; a regulatory feature
    dict(pos=300, ref="G", alt="A",
         info=ONE,
         csq=[block(Consequence="made_up_term", IMPACT="HIGH", SYMBOL="GENEX", Feature="TX6"),
              block(Consequence="regulatory_region_variant", IMPACT="MODIFIER",
                    Feature_type="RegulatoryFeature", Feature="REG1"),
              block(Consequence="stop_gained", IMPACT="HIGH", SYMBOL="GENEA", Feature="TX9",
                    HGVSc="TX9.3:c.7C>T", HGVSp="TP9.1:p.Gln3Ter", BIOTYPE="made_up"),
              block(Consequence="stop_gained", IMPACT="HIGH", SYMBOL="GENEB", Feature="TX8")],
         annovar=["exonic", "GENEA", "stopgain", ".", ".", "."],
         cava=["CAVA_TRANSCRIPT=NM_900005.1:TX9.1", "CAVA_CSN=c.1C>T:c.7C>T_p.Gln3X",
               "CAVA_CLASS=5PU:SG", "CAVA_SO=x:stop_gained", "CAVA_IMPACT=3:1",
               "CAVA_ALTANN=.:.", "CAVA_HGVSc=odd_shape", "CAVA_HGVSp=.:NP_900009.1:p.(Gln3Ter)"]),
    # 4: an insertion; counts from the calling caller with the most alternate reads
    dict(pos=400, ref="T", alt="TA",
         info=called(["CallerA", "CallerB", "CallerC"], ["CallerA", "CallerB"])
         + caller("ca", depth=40, reads=10, fraction=0.25)
         + caller("cb", verdict="LowQ", depth=30, reads=12, fraction=0.4)
         + caller("cc", verdict="RefCall", depth=50, reads=20, fraction=0.4)
         + ["pg_FILTER=AS_VQSR", "pg_AF=0.01", "pg_AF_one=0.01", "pg_COVERED", "pe_COVERED"],
         csq=[block(Consequence="intron_variant", IMPACT="MODIFIER", SYMBOL="GENEA", Feature="TX3")],
         annovar=["intronic", "GENEA", ".", ".", ".", "."],
         cava=[]),
    # 5: equal alternate reads: the first of the callers table; fraction from reads and depth
    dict(pos=500, ref="G", alt="C",
         info=called(["CallerA", "CallerC"], ["CallerA", "CallerC"])
         + caller("ca", depth=36, reads=9, fraction=".") + caller("cc", depth=20, reads=9, fraction=0.45),
         csq=[block(Consequence="intron_variant", IMPACT="MODIFIER", SYMBOL="GENEA", Feature="TX3")],
         annovar=["intronic", "GENEA", ".", ".", ".", "."],
         cava=["CAVA_TRANSCRIPT=NM_900006.1:NM_900007.1", "CAVA_CSN=c.1-5G>C:c.9G>C",
               "CAVA_CLASS=INT:NSY", "CAVA_SO=intron_variant:missense_variant",
               "CAVA_IMPACT=3:2", "CAVA_ALTANN=.:.",
               "CAVA_HGVSc=NC_900000.1(NM_900006.1):c.1-5G>C:NC_900000.1(NM_900007.1):c.9G>C",
               "CAVA_HGVSp=.:NP_900007.1:p.(Asp3His)"]),
    # 6: no caller calls it; ANNOVAR has no row
    dict(pos=600, ref="C", alt="A",
         info=called(["CallerC"], []) + caller("cc", verdict="RefCall", reads=3),
         csq=[block(Consequence="intron_variant", IMPACT="MODIFIER", SYMBOL="GENEA", Feature="TX3",
                    Existing_variation="rs66&COSV9")],
         annovar=None, cava=[]),
    # 7 and 8: a joined record and its component
    dict(pos=700, ref="AC", alt="GT",
         info=ONE + ["MNV_OF=700,701", "MNV_EVIDENCE=READS(5_of_6)|PHASE_SET", "MNV_READS=5,6,9"],
         csq=[block(Consequence="missense_variant", IMPACT="MODERATE", SYMBOL="GENEA", Feature="TX3")],
         annovar=["exonic", "GENEA", "nonsynonymous SNV", ".", ".", "."], cava=[]),
    dict(pos=700, ref="A", alt="G",
         info=ONE + ["MNV_PARENT=chrT:700:AC:GT"],
         csq=[block(Consequence="missense_variant", IMPACT="MODERATE", SYMBOL="GENEA", Feature="TX3")],
         annovar=["exonic", "GENEA", "nonsynonymous SNV", ".", ".", "."], cava=[]),
    # 9: VEP gave nothing: ANNOVAR's gene and consequence
    dict(pos=900, ref="T", alt="C", info=ONE, csq=None,
         annovar=["exonic", "GENEC", "nonsynonymous SNV", ".", ".", "rs90"], cava=[]),
    # 10: a later position that a sort by text would put before 200
    dict(pos=1000, ref="A", alt="T", info=ONE,
         csq=[block(Consequence="intergenic_variant", IMPACT="MODIFIER", Feature_type="")],
         annovar=["intergenic", "NONE", ".", ".", ".", "."], cava=[]),
]


def write_inputs(folder, records=RECORDS, csq_header=True, info_ids=INFO_IDS,
                 annovar_columns=ANNOVAR_COLUMNS, cava_leave_out=()):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    head = ["##fileformat=VCFv4.2", "##source=constructed",
            '##variant_source=<ID=SetG,prefix=pg,version="made up">',
            '##VEP="vX" cache="made up"']
    head += ['##INFO=<ID=%s,Number=1,Type=String,Description="x">' % name for name in info_ids]
    if csq_header:
        head.append('##INFO=<ID=CSQ,Number=.,Type=String,Description="Consequence annotations '
                    'from Ensembl VEP. Format: %s">' % "|".join(CSQ))
    head.append("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO")
    vep, cava, annovar = list(head), list(head), ["\t".join(annovar_columns)]
    for number, record in enumerate(records):
        cells = ["chrT", str(record["pos"]), ".", record["ref"], record["alt"], ".", "."]
        info = list(record["info"])
        vep.append("\t".join(cells + [";".join(
            info + (["CSQ=" + ",".join(record["csq"])] if record["csq"] else []))]))
        if number not in cava_leave_out:
            cava.append("\t".join(cells + [";".join(info + record["cava"])]))
        if record["annovar"] is not None:
            row = dict(zip(ANNOVAR_COLUMNS,
                           ["chrT", str(record["pos"]), record["ref"], record["alt"],
                            "chrT", str(record["pos"]), str(record["pos"]), record["ref"],
                            record["alt"]] + record["annovar"]))
            annovar.append("\t".join(row[name] for name in annovar_columns))
    (folder / "vep.vcf").write_text("\n".join(vep) + "\n")
    (folder / "cava.vcf").write_text("\n".join(cava) + "\n")
    (folder / "annovar.tsv").write_text("\n".join(annovar) + "\n")
    (folder / "annovar_tables.tsv").write_text(
        "table\tkind\tfile\tbytes\tlast_changed\ntabA\tg\tbld_tabA.txt\t12\t2020-01-02\n")
    (folder / "callers.tsv").write_text("\n".join(CALLERS) + "\n")
    (folder / "sources.tsv").write_text("\n".join(SOURCES) + "\n")
    return folder


def run(folder):
    folder = Path(folder)
    done = subprocess.run(
        [PY, str(SCRIPT), "--sample", "CASE", "--vep-vcf", "vep.vcf", "--annovar", "annovar.tsv",
         "--annovar-tables", "annovar_tables.tsv", "--cava-vcf", "cava.vcf",
         "--callers-table", "callers.tsv", "--sources-table", "sources.tsv",
         "--rules", str(ASSETS / "small_variant_rules.tsv"),
         "--severity", str(ASSETS / "small_variant_consequence_severity.tsv"),
         "--columns", str(ASSETS / "small_variant_columns.tsv"), "--out", "annotated.tsv"],
        capture_output=True, text=True, cwd=folder)
    notes, names, rows, raw = [], [], [], []
    table = folder / "annotated.tsv"
    if table.is_file():
        lines = table.read_text().splitlines()
        notes = [line for line in lines if line.startswith("# ")]
        body = [line for line in lines if not line.startswith("# ")]
        if body:
            names = body[0].split("\t")
            raw = [line.split("\t") for line in body[1:]]
            rows = [dict(zip(names, cells)) for cells in raw]
    return {"code": done.returncode, "stderr": done.stderr, "notes": notes, "names": names,
            "rows": rows, "raw": raw}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        result = run(write_inputs(tmp / "all"))
        rows = result["rows"]
        if result["code"] != 0 or len(rows) != len(RECORDS):
            check("the script runs on the constructed records", False,
                  result["stderr"][-600:])
            return finish()
        r1, r2, r3, r4, r5, r6, r7, r8, r9, r10 = rows

        print("The consequence of a record")
        check("1 a MANE Select transcript is reported even when another transcript's "
              "consequence is more severe and carries VEP's pick",
              (r1["Gene"], r1["Consequence"], r1["HGVSc"], r1["HGVSp"], r1["IMPACT"])
              == ("GENEA", "synonymous_variant", "TX2.4:c.5A>G", "TP2.1:p.Lys2%3D", "LOW")
              and (r1["MANE_SELECT"], r1["Canonical"], r1["SIFT"], r1["PolyPhen"], r1["HGVSg"])
              == ("NM_900001.1", "YES", "tolerated(1)", "benign(0)", "chrT:g.100A>G")
              and (r1["AF_1KG"], r1["gnomAD_exome_AF"], r1["gnomAD_genome_AF"], r1["Max_AF"])
              == ("0.1", "0.2", "0.3", "0.4")
              and (r1["Feature"], r1["EXON"], r1["Protein_position"], r1["Amino_acids"])
              == ("TX2", "2/9", "2", "K"), str({k: r1[k] for k in ("Gene", "Consequence")}))
        check("2 without a MANE Select transcript: the most severe, among equals the one VEP "
              "picks, among equals the first; a term that is not in the severity table ranks "
              "last",
              (r2["Feature"], r2["HGVSp"]) == ("TX5", "TP5.1:p.Arg10Trp")
              and (r3["Feature"], r3["Gene"], r3["Consequence"]) == ("TX9", "GENEA", "stop_gained"),
              "%s %s" % (r2["Feature"], r3["Feature"]))
        entries1 = r1["VEP_Transcripts"].split(";")
        entries3 = r3["VEP_Transcripts"].split(";")
        check("3 the column of all transcripts: one entry per transcript with its flags; a "
              "consequence that is not on a transcript is left out; separators inside values "
              "are replaced",
              entries1 == ["TX1|protein_coding|missense_variant|TX1.1:c.9A>G|TP1.1:p.Lys3Arg|PICK",
                           "TX2|protein_coding|synonymous_variant|TX2.4:c.5A>G|TP2.1:p.Lys2%3D|"
                           "REPORTED+MANE:NM_900001.1+CANONICAL"]
              and len(entries3) == 3 and not any("REG1" in entry for entry in entries3)
              and entries3[1] == "TX9|made_up|stop_gained|TX9.3:c.7C>T|TP9.1:p.Gln3Ter|REPORTED"
              and merge_script.all_transcripts([{"Feature": "TX|1", "BIOTYPE": "a;b"}], None)
              == "TX/1|a,b||||"
              and r9["VEP_Transcripts"] == "." and r10["VEP_Transcripts"] == ".",
              r3["VEP_Transcripts"])

        print("The callers")
        check("4 the counts come from the calling caller with the most alternate reads, the "
              "first of the callers table among equals; the fraction from reads and depth "
              "when the caller gives none",
              (r4["ALT_COUNT"], r4["REF_COUNT"], r4["VAF_pct"], r4["Counts_From"])
              == ("12", "18", "40.0", "CallerB")
              and (r5["ALT_COUNT"], r5["REF_COUNT"], r5["VAF_pct"], r5["Counts_From"])
              == ("9", "27", "25.0", "CallerA"),
              str([r4[c] for c in ("ALT_COUNT", "REF_COUNT", "VAF_pct", "Counts_From")]
                  + [r5[c] for c in ("ALT_COUNT", "REF_COUNT", "VAF_pct", "Counts_From")]))
        check("5 only callers whose record is a call are counted and named; verdicts of the "
              "calling callers; the spread of their reads; a record no caller calls has no "
              "counts",
              (r4["VariantCaller_Count"], r4["Callers"], r4["Callers_With_Record"],
               r4["Caller_Verdicts"], r4["Alt_Reads_Spread"])
              == ("2", "CallerA,CallerB", "CallerA,CallerB,CallerC",
                  "CallerA=PASS,CallerB=LowQ", "2")
              and r4["cc_FILTER"] == "RefCall" and r4["cc_ALT"] == "20"
              and r1["Alt_Reads_Spread"] == "." and r5["Alt_Reads_Spread"] == "0"
              and (r6["VariantCaller_Count"], r6["Callers"], r6["Caller_Verdicts"],
                   r6["ALT_COUNT"], r6["REF_COUNT"], r6["VAF_pct"], r6["Counts_From"])
              == ("0", ".", ".", ".", ".", ".", "."),
              str([r4["Caller_Verdicts"], r6["ALT_COUNT"]]))
        check("6 the notes of a joined record and of its component, in the targeted "
              "pipeline's form",
              r7["MNV_Note"] == "MNV of 700,701 (READS(5 of 6)|PHASE_SET)"
              and r8["MNV_Note"] == "component of chrT:700:AC:GT" and r1["MNV_Note"] == ".",
              r7["MNV_Note"] + " / " + r8["MNV_Note"])

        print("ANNOVAR and the exact-allele sources")
        check("7 the COSMIC identifier: ANNOVAR's cell when it is an identifier, else those "
              "of VEP's existing variation, else none",
              (r1["COSMIC_ID"], r1["COSMIC_ANNOVAR"]) == ("COSV111", "COSV111")
              and (r2["COSMIC_ID"], r2["COSMIC_ANNOVAR"]) == ("COSV222&COSM33", "3")
              and r3["COSMIC_ID"] == "." and r6["COSMIC_ID"] == "COSV9",
              "%s %s %s" % (r1["COSMIC_ID"], r2["COSMIC_ID"], r3["COSMIC_ID"]))
        check("8 ClinVar is that of the source joined by exact allele; ANNOVAR's stands "
              "beside it",
              (r1["ClinVar"], r1["ClinVar_ANNOVAR"], r1["clinvar_ID"]) == ("Benign",
                                                                             "Likely_benign", "77")
              and (r2["ClinVar"], r2["ClinVar_ANNOVAR"]) == (".", "."),
              "%s %s" % (r1["ClinVar"], r1["ClinVar_ANNOVAR"]))
        check("9 the dbSNP identifier is ANNOVAR's, VEP's existing variation when ANNOVAR has "
              "no row; ANNOVAR's gene and consequence only when VEP gave none",
              r1["rsID"] == "rs10" and r2["rsID"] == "." and r6["rsID"] == "rs66&COSV9"
              and (r9["Gene"], r9["Consequence"], r9["rsID"], r9["IMPACT"])
              == ("GENEC", "nonsynonymous SNV", "rs90", ".")
              and r1["Gene"] == "GENEA" and r10["Gene"] == ".",
              "%s %s %s" % (r6["rsID"], r9["Gene"], r9["Consequence"]))
        check("10 population columns: the highest single population and its name; listed, "
              "absent, fails its filter, not looked up",
              (r1["pg_highest_population_AF"], r1["pg_highest_population"],
               r1["max_population_frequency"]) == ("0.5", "AF_two", "0.5")
              and r1["population_status"] == "PopSet: genomes listed; exomes absent"
              and r2["population_status"] == "absent from PopSet genomes and exomes"
              and r2["max_population_frequency"] == "."
              and r3["population_status"]
              == "not assessed: outside the regions of the PopSet extract"
              and (r3["pg_COVERED"], r1["pg_COVERED"]) == ("no", "yes")
              and r4["population_status"]
              == "PopSet: genomes fails its filter (AS_VQSR); exomes absent",
              " / ".join(r["population_status"] for r in (r1, r2, r3, r4)))

        print("CAVA")
        check("11 CAVA's description is that of VEP's MANE Select transcript, else of VEP's "
              "transcript, else the first",
              (r1["CAVA_Transcript"], r1["CAVA_CSN"]) == ("NM_900001.2", "c.5A>G_p.Lys2=")
              and (r3["CAVA_Transcript"], r3["CAVA_Class"]) == ("TX9.1", "SG")
              and (r2["CAVA_Transcript"], r2["CAVA_Impact"]) == ("NM_900003.1", "2")
              and r5["CAVA_Transcript"] == "NM_900006.1",
              "%s %s %s" % (r1["CAVA_Transcript"], r3["CAVA_Transcript"], r5["CAVA_Transcript"]))
        check("12 several transcripts in one record are split by transcript, also where the "
              "separator stands inside a description; an unexpected shape keeps the whole "
              "string; a record CAVA does not describe has no value",
              r1["CAVA_HGVSc"] == "NC_900000.1(NM_900001.2):c.5A>G"
              and r1["CAVA_HGVSp"] == "NP_900001.1:p.(Lys2=)" and r1["CAVA_SO"] == "synonymous_variant"
              and r3["CAVA_HGVSc"] == "odd_shape" and r3["CAVA_HGVSp"] == "NP_900009.1:p.(Gln3Ter)"
              and r5["CAVA_HGVSp"] == "." and r5["CAVA_HGVSc"] == "NC_900000.1(NM_900006.1):c.1-5G>C"
              and all(r4[c] == "." for c in ("CAVA_CSN", "CAVA_HGVSc", "CAVA_HGVSp",
                                             "CAVA_Transcript", "CAVA_Class", "CAVA_SO",
                                             "CAVA_Impact", "CAVA_AltAnn")),
              "%s | %s | %s" % (r1["CAVA_HGVSc"], r3["CAVA_HGVSp"], r5["CAVA_HGVSp"]))
        check("13 the protein change of VEP against CAVA's: MATCH, DIFFER, NA",
              [r["CAVA_HGVSp_Match"] for r in (r1, r2, r3, r4, r5)]
              == ["MATCH", "DIFFER", "MATCH", "NA", "NA"],
              str([r["CAVA_HGVSp_Match"] for r in (r1, r2, r3, r4, r5)]))

        print("The table")
        columns = Columns(ASSETS / "small_variant_columns.tsv")
        theirs = [row["column"] for row in columns.rows
                  if row["origin"] == "tspipe" and row["all_rows"] != "."
                  and row["written_by"] in ("callers", "joining", "annotation")]
        theirs.sort(key=lambda name: columns.order("all_rows").index(name))
        names = result["names"]
        group_a = ["%s_%s" % (p, f) for p in ("ca", "cb", "cc")
                   for f in ("FILTER", "QUAL", "GT", "DP", "ALT", "AF")]
        group_s = ["pg_FILTER", "pg_AF", "pg_AF_one", "pg_AF_two", "pg_COVERED",
                   "pg_highest_population_AF", "pg_highest_population",
                   "pe_FILTER", "pe_AF", "pe_AF_one", "pe_COVERED",
                   "pe_highest_population_AF", "pe_highest_population",
                   "clinvar_ID", "clinvar_CLNSIG"]
        own = names[len(theirs):]
        check("14 the targeted pipeline's 41 columns in its order, then this pipeline's own, "
              "with the group of each caller and of each source written out",
              len(theirs) == 41 and names[:41] == theirs and names[0] == "Sample"
              and names[40] == "VEP_Transcripts"
              and own[0] == "Callers_With_Record" and own[1:19] == group_a
              and own[19:21] == ["Counts_From", "Alt_Reads_Spread"]
              and own[-18:-3] == group_s
              and own[-3:] == ["max_population_frequency", "population_status", "Max_AF_Populations"]
              and (r1["Max_AF"], r1["Max_AF_Populations"]) == ("0.4", "gnomADe_XYZ&XYZ")
              and not any("{" in name for name in names) and len(set(names)) == len(names),
              str(own))
        check("15 one row per record in the order of the call file; no empty cell; the head "
              "lines give the sources, VEP, ANNOVAR's tables and the rule of the choice",
              [(r["Start"], r["Ref"]) for r in rows]
              == [(str(rec["pos"]), rec["ref"]) for rec in RECORDS]
              and all(len(cells) == len(names) and all(cell != "" for cell in cells)
                      for cells in result["raw"])
              and (r4["End"], r7["End"], r1["Sample"], r1["Chr"]) == ("400", "701", "CASE", "chrT")
              and any("variant_source=" in note for note in result["notes"])
              and any(note.startswith("# VEP=") for note in result["notes"])
              and any("ANNOVAR table tabA (g): bld_tabA.txt" in note for note in result["notes"])
              and any("MANE Select" in note for note in result["notes"]),
              str(result["notes"]))

        stops = {
            "no_csq": run(write_inputs(tmp / "no_csq", csq_header=False)),
            "column": run(write_inputs(tmp / "column", annovar_columns=[
                name for name in ANNOVAR_COLUMNS if name != "CLNSIG"])),
            "cava": run(write_inputs(tmp / "cava", cava_leave_out=(2,))),
            "clinvar": run(write_inputs(tmp / "clinvar", info_ids=[
                name for name in INFO_IDS if name != "clinvar_CLNSIG"])),
        }
        check("16 the script stops without a VEP annotation, when a column of ANNOVAR named "
              "in the rules is not there, when CAVA lacks a record, and when the ClinVar "
              "field is not in the call file",
              all(stop["code"] == 1 and "ERROR" in stop["stderr"] for stop in stops.values())
              and "CLNSIG" in stops["column"]["stderr"]
              and "chrT:300" in stops["cava"]["stderr"]
              and "clinvar_CLNSIG" in stops["clinvar"]["stderr"],
              " | ".join(stop["stderr"][-160:] for stop in stops.values()))

    print("The modules and the parameter")
    vep = (MODULES / "vep_small_variants.nf").read_text() \
        if (MODULES / "vep_small_variants.nf").is_file() else ""
    command = vep.split("script:", 1)[-1]
    config = CONFIG.read_text()
    check("17 the VEP step: the targeted pipeline's options; the transcript filter of the "
          "run, the merged cache and the given reference; not VEP's --pick; records in and "
          "out compared; a stub",
          "--flag_pick --everything --hgvs --hgvsg --symbol --canonical --mane_select" in command
          and '--transcript_filter "${params.vep_transcript_filter}"' in command
          and "--merged" in command and "--use_given_ref" in command
          and "--offline --cache" in command and re.search(r"--pick\b", command) is None
          and "join_variant_sources.py" in command and "n_out" in command
          and "stub:" in vep and "versions.yml" in vep
          and re.search(r"^\s*vep_transcript_filter\s*=\s*'[^']+'\s*$", config, re.M) is not None)
    merge = (MODULES / "merge_variant_annotations.nf").read_text() \
        if (MODULES / "merge_variant_annotations.nf").is_file() else ""
    check("18 the merge step calls the script with the three annotations and the five "
          "tables, names the script it imports, compares rows with records and has a stub",
          "merge_variant_annotations.py" in merge and "small_variant_assets.py" in merge
          and all(option in merge for option in (
              "--vep-vcf", "--annovar ", "--annovar-tables", "--cava-vcf", "--callers-table",
              "--sources-table", "--rules", "--severity", "--columns"))
          and "n_in + 1" in merge and "stub:" in merge and "versions.yml" in merge)
    return finish()


def finish():
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  FAILED: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
