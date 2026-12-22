#!/usr/bin/env python3
"""
# Handoff: tool outputs on aWGS_AL_v2 (in progress)

Branch `overhaul/v0.2`. Nothing pushed. This note is written as the phase goes;
sections are added as each part closes.

Limit of every statement below: regression only. Calls are reported; which are
true is for the laboratory to judge against its orthogonal results.

## Copy number

### 1. ichorCNA reports tumour fraction 0 on all three validation samples (open, parked 22 Dec 2026)

Nothing in ichorCNA or its settings was changed. ICHORKARYO, the karyotype
plots and GENEBAF are not ported. Four decisions are open (below).

**Cause.** The ichorCNA run script (`runIchorCNA.R`, 0.4.0) sets the normal
fraction to 1, which prints as tumour fraction 0, when on the training
chromosomes the largest altered segment has 50 bins or fewer
(`--minSegmentBins`) and 5% or less of the bins are altered
(`--altFracThreshold`). The pipeline trains on the even chromosomes only
(`params.ichorcna_chrtrain`).

- Acute myeloid case: the only event is the loss of chromosome 7, which is not
  a training chromosome, so nothing counts as altered.
- B-lymphoblastic case: the only event is a 27 Mb loss on distal 4q (27 bins,
  2% of the bins), below both limits.
- Mixed phenotype case: no segment is called; 0 is the only possible output.

The segments are called the same in every variant below; only the reported
fraction changes.

**Scratch fits on the run's own bin counts** (tumour fraction):

| setting | acute myeloid (49% blasts) | B-lymphoblastic (90%) | mixed phenotype (89%) |
|---|---|---|---|
| as run (even chromosomes) | 0 | 0 | 0 |
| train on all autosomes | 0.89 | 0 | 0 |
| all autosomes, limits lowered to 5 bins and 0.1% | 0.89 | 0.77 | 0 |
| even chromosomes, limits off | 0 | 0.77 | 0 |
| started from 1 minus blasts, estimated | 0.89 | 0.77 | 0 |
| fixed at 1 minus blasts | 0.49 | 0.90 | 0 (printed although the fit was fixed at 0.89) |

Starting the fit from the blast percentage changes nothing. Fixing it there
returns the number put in, and the reset rule still prints 0 when no segment
is altered.

**Chromosome 7 in the acute myeloid case.**

- Depth: log2 ratio -0.85 over all 158 bins, 1.11 copies on average, one copy
  in 89% of cells.
- Allele fractions (Clair3 single-nucleotide calls at depth 20 or more, 11,308
  sites on chromosome 7): 2% lie between 0.35 and 0.65, against 59% on the
  other autosomes; the major-allele group has median 0.906, one copy in 90% of
  cells. The minor-allele group (median 0.19) is biased upward because the
  caller misses the lowest fractions and is not relied on.
- Known results: FISH 95%; blasts 49%.

**Consequences for a purity rule.** The blast percentage is not the clone
fraction (49% against about 90% here). A leukaemia without a chromosomal copy
change gives ichorCNA nothing to estimate from, so 0 means "not estimable",
not "no tumour". The IKZF1 deletion of the B-lymphoblastic case (51 kb) is far
below the 1 Mb bins and comes from the structural and gene-level calls.

**Open decisions (laboratory).**

1. Training set: all autosomes, or the even chromosomes as now.
2. Reset rule: keep 50 bins and 5%, or lower them.
3. Wording when no segment is altered: "not estimable from copy number"
   instead of 0.
4. Blast percentage: left out of the fit, a start value, or a fixed value.

Scratch files: `/goast/tmp/claude_phase1/ichor/` (run script, per-setting
output, allele-fraction script).

### 2. Gene-level copy number reference (decided 22 Dec 2026, not yet done)

No panel of normals exists. The run-mate route stays; every output is to be
labelled "run-mate reference, no panel of normals" and the reference becomes a
parameter.

## Small variants (part B), built on the design of the targeted pipeline

Limit of everything below: regression and scratch runs only. Which calls are
true is the laboratory's to judge against its own results.

### What runs now on aWGS_AL_v2 (legacy panels unchanged)

| step | process | commit |
|---|---|---|
| every record of Clair3, ClairS-TO and DeepSomatic, one row per variant | DEEPSOMATIC, UNION_SMALL_VARIANTS | 7fcf79e |
| gnomAD v4.1 and ClinVar by exact allele (self-tested), VEP 113, all-rows table, selection label | ANNOTATE_SMALL_VARIANTS | 8da3014 |
| OncoVI on the selection | SCORE_ONCOVI | 21cd08f |
| VariantValidator, GeneBe, MobiDetails, OncoKB on the selection, shared cache | QUERY_VARIANT_SERVICES | 24acc03 |
| Filter label, all-rows and PASS tables | LABEL_SMALL_VARIANTS | 2728309 |
| optional expected-variant check | CHECK_EXPECTED_VARIANTS | 3b21294 |

No step removes a row. Rows per sample in the scratch runs: 287,248
(B-lymphoblastic), 290,436 (acute myeloid), 287,156 (mixed phenotype), in and
out of every step. Selection: 199 / 289 / 215 rows.

Reference data, outside the repository, each with a VERSION.tsv:
`/goast/leukemia_awgs_refs/gnomad/v4.1_panel_AL_v2_2026-12-22` (3.6 GB),
`/goast/leukemia_awgs_refs/clinvar/2026-12-22` (file date 15 Dec 2026),
`/goast/leukemia_awgs_refs/service_cache` (26 MB),
`/goast/leukemia_awgs_refs/envs/oncovi` (OncoVI's own environment).

To have the service credentials in the run, start it as
`bin/with_service_credentials.py -- nextflow run ...`; without them GeneBe and
OncoKB read "not assessed" and nothing fails.

### Not yet run for real

The six processes have run under Nextflow as stubs only. Their scripts ran by
hand, in order, on the three samples. The first real run is the closing run of
this phase.

### Findings

1. ClairS-TO published nothing on any panel (directory output declared beside
   its files). Fixed in 7fcf79e.
2. VEP's cache missed 457 of 4,357 gnomAD v4.1 records sampled (all rare);
   the extract returns all of them. VEP's clinical-significance field is not
   specific to the allele and is no longer carried.
3. Clair3 and ClairS-TO report 43 to 46 rows per sample up to 34 bp past
   interval ends. The gnomAD extract is padded by 1 kb, and a row outside the
   regions of an extract reads "not assessed", never "absent".
4. OncoVI stops on a protein notation it cannot read; the step isolates such a
   row and scores the rest.
5. OncoKB calls two intronic indels of the acute myeloid sample "Likely
   Oncogenic" through its genomic-change lookup; shown as OncoKB gives it.

### Open, for the laboratory

- The two proposed rules (NO_CALLER_PASS; LOW_ALT_READS below 5) are in the
  filters table, not active.
- Whether a ClinVar oncogenicity or somatic-impact entry should also keep a
  common variant in the selection (today only the germline terms do).
- OncoVI's three value columns are empty on rows that were not scored (the
  status column carries the reason); the service columns carry the words in
  every cell. Say if OncoVI's should match.
- The earlier Clair3-only path (VEP_ANNOTATE_CLAIR3, FILTER_AL_REPORT) still
  runs beside the new one on aWGS_AL_v2 and still feeds the report. Retiring
  it on this panel belongs to the reporting phase.
- The all-rows table is about 460 MB per sample (141 columns).
- OncoVI's clone differs from its pinned commit in two files (not ours).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/query_variant_services.py': [('                  environment, offline and not in the cache, ...).\n\n', '                  environment, offline and not in the cache, ...).\n\nWhat each service assumed: for every service four columns say on which\ntranscript and with which consequence the service read the variant, and\nwhether that differs from the VEP row of the table (one rule for all\nservices, function compare):\n  <prefix>_assumed_transcript, <prefix>_assumed_consequence   as the service gives them\n  <prefix>_differs_from_vep   yes, no, or "not compared"\n  <prefix>_difference         what differs, or why nothing was compared\n"yes" when, of what the service states, a consequence term is not among the\nVEP terms of the row, or (same transcript only) the coding or the protein\nchange is written differently. Another transcript alone is named in\n<prefix>_difference and is not a "yes". The answer of a service is shown as\ngiven; nothing is corrected.\n\n'), ('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('NOT_ASSESSED = "not assessed"\n\n', 'NOT_ASSESSED = "not assessed"\nNOT_COMPARED = "not compared"\nCOMPARE_COLUMNS = ["assumed_transcript", "assumed_consequence", "differs_from_vep", "difference"]\n# columns of the VEP row the services are compared with\nVEP = {"ensembl": "Feature", "refseq": "MANE_SELECT", "terms": "Consequence",\n       "coding": "HGVSc", "protein": "HGVSp"}\n\n'), ('\nclass Adapter:\n', '\ndef given(x):\n    """A cell or an answer field with a value; \'\', \'.\', None and \'p.?\' are none."""\n    x = "" if x is None else str(x).strip()\n    return "" if x in (".", "-", "None", "p.?", "p.(?)") else x\n\n\ndef accession(x):\n    return given(x).split(".")[0]\n\n\ndef change(x):\n    """The c. or p. part of a description, written one way."""\n    x = given(x).split(":")[-1].replace("%3D", "=").replace("(", "").replace(")", "")\n    return "" if x == "p.?" else x\n\n\ndef split_terms(x):\n    return [t for t in re.split(r"[&,]", given(x)) if t]\n\n\ndef compare(row, assumed):\n    """One rule for every service. assumed: transcript, terms (list), coding,\n    protein, text, as the service states them. Returns the four cells."""\n    transcript = given(assumed.get("transcript"))\n    text = given(assumed.get("text"))\n    out = {"assumed_transcript": transcript or "none given",\n           "assumed_consequence": text or "none given"}\n    terms = [t for t in assumed.get("terms") or [] if given(t)]\n    coding, protein = change(assumed.get("coding")), change(assumed.get("protein"))\n    if not (terms or coding or protein):\n        out["differs_from_vep"] = NOT_COMPARED\n        out["difference"] = "not compared: the service states no consequence for this variant"\n        return out\n    missing = [c for c in VEP.values() if c not in row]\n    if missing:\n        out["differs_from_vep"] = NOT_COMPARED\n        out["difference"] = f"not compared: the table has no column {\', \'.join(missing)}"\n        return out\n    vep_terms = split_terms(row[VEP["terms"]])\n    if not vep_terms:\n        out["differs_from_vep"] = NOT_COMPARED\n        out["difference"] = "not compared: the row has no VEP consequence"\n        return out\n    notes, differs, compared = [], False, []\n    mine = [a for a in (accession(row[VEP["ensembl"]]), accession(row[VEP["refseq"]])) if a]\n    same_transcript = bool(transcript) and accession(transcript) in mine\n    if transcript and not same_transcript:\n        # the VEP accession of the same kind as the one the service names\n        same_kind = VEP["ensembl"] if transcript.startswith("ENS") else VEP["refseq"]\n        shown = given(row[same_kind]) or given(row[VEP["ensembl"]]) or "none"\n        notes.append(f"other transcript (service {transcript}, VEP {shown})")\n    if not given(row[VEP["refseq"]]):\n        notes.append("the VEP row is not on a MANE Select transcript")\n    if terms:\n        compared.append("terms")\n        extra = [t for t in terms if t not in vep_terms]\n        if extra:\n            differs = True\n            notes.append(f"consequence (service {\',\'.join(terms)}; VEP {\'&\'.join(vep_terms)})")\n    if same_transcript:\n        for name, mine_value, theirs in (("coding change", change(row[VEP["coding"]]), coding),\n                                         ("protein change", change(row[VEP["protein"]]), protein)):\n            if theirs and mine_value:\n                compared.append(name)\n                if theirs != mine_value:\n                    differs = True\n                    notes.append(f"{name} (service {theirs}; VEP {mine_value})")\n    if not compared:\n        out["differs_from_vep"] = NOT_COMPARED\n        out["difference"] = "not compared: " + ("; ".join(notes) or "nothing in common to compare")\n        return out\n    out["differs_from_vep"] = "yes" if differs else "no"\n    out["difference"] = "; ".join(notes) or "none"\n    return out\n\n\nclass Adapter:\n'), ('    def parse(self, answer, version):\n        raise NotImplementedError\n\n\n', '    def parse(self, answer, version):\n        raise NotImplementedError\n\n    def assumed(self, answer):   # -> transcript, terms, coding, protein, text\n        return {}\n\n\n'), ('        return out\n\n\nclass GeneBe(Adapter):\n', '        return out\n\n    def assumed(self, answer):\n        p = self.parse(answer, "")\n        c = given(p["hgvs_c"])\n        return {"transcript": c.split(":")[0] if ":" in c else "", "terms": [],\n                "coding": c, "protein": p["hgvs_p"],\n                "text": " ".join(x for x in (change(c), given(p["hgvs_p"]).split(":")[-1]) if x)}\n\n\nclass GeneBe(Adapter):\n'), ('                "transcript": str(answer.get("transcript") or "")}\n\n\nclass MobiDetails(Adapter):\n', '                "transcript": str(answer.get("transcript") or "")}\n\n    def assumed(self, answer):\n        transcript = given(answer.get("transcript"))\n        entry = next((c for c in answer.get("consequences") or []\n                      if isinstance(c, dict) and c.get("transcript") == transcript), {})\n        effect = answer.get("effect")\n        terms = effect if isinstance(effect, list) else split_terms(effect)\n        return {"transcript": transcript, "terms": terms, "coding": entry.get("hgvs_c"),\n                "protein": entry.get("hgvs_p"), "text": ",".join(terms)}\n\n\nclass MobiDetails(Adapter):\n'), ('        return "api_" + datetime.date.today().strftime("%Y-%m")\n', '        return "api_cli_" + datetime.date.today().strftime("%Y-%m")\n'), ('        return {key_of(r): http(f"{self.base}/api/variant/exists/{urllib.parse.quote(g)}")}\n', '        answer = http(f"{self.base}/api/variant/exists/{urllib.parse.quote(g)}")\n        if answer.get("mobidetails_id"):\n            # the record itself, for the transcript and the names the service uses\n            time.sleep(float(self.spec["min_interval_s"] or 0))\n            answer["record"] = http(f"{self.base}/api/variant/{int(answer[\'mobidetails_id\'])}/cli/")\n        return {key_of(r): answer}\n'), ('        return {"id": "not in MobiDetails", "url": "not in MobiDetails"}\n\n', '        return {"id": "not in MobiDetails", "url": "not in MobiDetails"}\n\n    def assumed(self, answer):\n        rec = answer.get("record") or {}\n        names, pos = rec.get("nomenclatures") or {}, rec.get("positions") or {}\n        kind = given(pos.get("proteinType"))\n        so = given(pos.get("proteinTypeSoAccession"))\n        text = " ".join(x for x in (given(names.get("cName")), given(names.get("pName")),\n                                    f"[{kind}{\' SO:\' + so if so else \'\'}]" if kind else "") if x)\n        return {"transcript": (rec.get("gene") or {}).get("RefSeqTranscript"), "terms": [],\n                "coding": names.get("cName"), "protein": names.get("pName"), "text": text}\n\n'), ('                "data_version": str(answer.get("dataVersion") or version)}\n\n\nADAPTERS = {"variantvalidator": VariantValidator, "genebe": GeneBe,\n', '                "data_version": str(answer.get("dataVersion") or version)}\n\n    def assumed(self, answer):\n        q = answer.get("query") or {}\n        terms = split_terms(q.get("consequence"))\n        alteration = given(q.get("alteration"))\n        return {"transcript": q.get("canonicalTranscript"), "terms": terms, "coding": "", "protein": "",\n                "text": ",".join(terms) + (f" ({alteration})" if alteration and terms else "")}\n\n\nADAPTERS = {"variantvalidator": VariantValidator, "genebe": GeneBe,\n'), ('    cols = [f"{p}_{c}" for c in adapter.columns]\n', '    cols = [f"{p}_{c}" for c in adapter.columns + COMPARE_COLUMNS]\n'), ('    counts = {"asked": 0, "from_cache": 0, "not_assessed": 0, "not_queried": 0}\n\n', '    counts = {"asked": 0, "from_cache": 0, "not_assessed": 0, "not_queried": 0}\n    flags = {"yes": 0, "no": 0, NOT_COMPARED: 0}\n\n    def put(row, answer):\n        row.update({f"{p}_{k}": v for k, v in adapter.parse(answer, version).items()})\n        cells = compare(row, adapter.assumed(answer))\n        row.update({f"{p}_{k}": v for k, v in cells.items()})\n        flags[cells["differs_from_vep"]] += 1\n\n'), ('            row.update({f"{p}_{k}": v for k, v in adapter.parse(json.loads(f.read_text())["answer"], version).items()})\n', '            put(row, json.loads(f.read_text())["answer"])\n'), ('            row.update({f"{p}_{c}": v for c, v in adapter.parse(answers[k], version).items()})\n', '            put(row, answers[k])\n'), ('        f"{counts[\'not_queried\']} not queried")\n', '        f"{counts[\'not_queried\']} not queried; against VEP: {flags[\'yes\']} differ, {flags[\'no\']} agree, "\n        f"{flags[NOT_COMPARED]} not compared")\n')], 'tests/test_query_variant_services.py': [(' 11. no row is removed; no cell of a service column is empty\n"""\n', ' 11. no row is removed; no cell of a service column is empty\n 12. what each service assumed (transcript, consequence) is a column, and one\n     rule flags a difference from the VEP row: a term VEP does not have, or a\n     differently written change on the same transcript; another transcript\n     alone is named, not flagged; nothing to compare reads "not compared"\n"""\n'), ('                                   "hgvs_predicted_protein_consequence": {"tlr": "NP_1.1:p.(Xaa1Yaa)"},\n', '                                   "hgvs_predicted_protein_consequence": {"tlr": "NP_1.1:p.(Xaa1Yaa)" if p != "103" else "NP_1.1:p.(Xaa1Zaa)"},\n'), ('            return self.reply({"mobidetails_id": 5, "url": "u"} if "101" in g else {"mobidetails_warning": "absent"})\n        if path.startswith("/okb/info"):\n', '            return self.reply({"mobidetails_id": 5, "url": "u"} if "101" in g else {"mobidetails_warning": "absent"})\n        if path.startswith("/mobi/api/variant/5/cli"):\n            return self.reply({"gene": {"RefSeqTranscript": "NM_1.1"},\n                               "nomenclatures": {"cName": "c.101A>G", "pName": "p.Xaa1Yaa"},\n                               "positions": {"proteinType": "missense", "proteinTypeSoAccession": "0001583"}})\n        if path.startswith("/okb/info"):\n'), ('                               "geneExist": True, "variantExist": False, "highestSensitiveLevel": None,\n                               "dataVersion": "v0.1"})\n', '                               "geneExist": True, "variantExist": False, "highestSensitiveLevel": None,\n                               "query": ({"consequence": "missense_variant", "canonicalTranscript": "ENST9", "alteration": "X1Y"}\n                                         if ",100," in path else\n                                         {"consequence": "intron_variant", "canonicalTranscript": "ENST7", "alteration": ""}\n                                         if ",101," in path else {"consequence": None, "canonicalTranscript": None}),\n                               "dataVersion": "v0.1"})\n'), ('                "acmg_criteria": "PM2", "gene_symbol": "GENEQ", "transcript": "NM_1.1"}\n', '                "acmg_criteria": "PM2", "gene_symbol": "GENEQ", "transcript": "NM_1.1",\n                "effect": "missense_variant" if v["pos"] != 101 else "missense_variant,splice_region_variant",\n                "consequences": [{"transcript": "NM_2.1", "hgvs_c": "c.9A>G"},\n                                 {"transcript": "NM_1.1", "hgvs_c": f"c.{v[\'pos\']}A>G", "hgvs_p": "p.Xaa1Yaa"}]}\n'), ('    head = ["sample", "chrom", "pos", "ref", "alt", "in_selection", "selection_reason"]\n    rows = [["PATIENT_LABEL_XYZ", "chrT", str(100 + i), "A", "G", "yes", "selected: consequence"] for i in range(4)]\n    rows.append(["PATIENT_LABEL_XYZ", "chrT", "200", "C", "T", "no", "not selected: consequence outside the selection"])\n', '    head = ["sample", "chrom", "pos", "ref", "alt", "in_selection", "selection_reason",\n            "Feature", "MANE_SELECT", "Consequence", "HGVSc", "HGVSp"]\n    rows = [["PATIENT_LABEL_XYZ", "chrT", str(100 + i), "A", "G", "yes", "selected: consequence",\n             "ENST9", "NM_1.4", "missense_variant", f"ENST9.2:c.{100 + i}A>G", "ENSP9.1:p.Xaa1Yaa"] for i in range(4)]\n    rows.append(["PATIENT_LABEL_XYZ", "chrT", "200", "C", "T", "no", "not selected: consequence outside the selection",\n                 "ENST9", "NM_1.4", "intron_variant", "", ""])\n'), ('    check("no empty cell", all(r[c] != "" for r in t for c in svc_cols))\n    sent = " ".join(f"{m} {path} {body}" for m, path, h, body in seen)\n', '    check("no empty cell", all(r[c] != "" for r in t for c in svc_cols))\n    check("assumed transcript and consequence shown as given", t[0]["vv_assumed_transcript"] == "NM_1.1" and\n          t[0]["vv_assumed_consequence"] == "c.100A>G p.(Xaa1Yaa)" and t[0]["genebe_assumed_consequence"] == "missense_variant"\n          and t[0]["oncokb_assumed_transcript"] == "ENST9" and t[0]["oncokb_assumed_consequence"] == "missense_variant (X1Y)"\n          and t[1]["mobidetails_assumed_consequence"] == "c.101A>G p.Xaa1Yaa [missense SO:0001583]", t[0])\n    check("agreement: no flag, version of the transcript ignored", all(\n        t[0][f"{s}_differs_from_vep"] == "no" and t[0][f"{s}_difference"] == "none" for s in ("vv", "genebe", "oncokb")),\n        [t[0][f"{s}_difference"] for s in ("vv", "genebe", "oncokb")])\n    check("protein change written differently on the same transcript: flag", t[3]["vv_differs_from_vep"] == "yes" and\n          "protein change (service p.Xaa1Zaa; VEP p.Xaa1Yaa)" in t[3]["vv_difference"], t[3]["vv_difference"])\n    check("a term VEP does not have: flag", t[1]["genebe_differs_from_vep"] == "yes" and\n          "consequence (service missense_variant,splice_region_variant; VEP missense_variant)" in t[1]["genebe_difference"],\n          t[1]["genebe_difference"])\n    check("other transcript and other term: flag names both", t[1]["oncokb_differs_from_vep"] == "yes" and\n          "other transcript (service ENST7, VEP ENST9)" in t[1]["oncokb_difference"] and\n          "consequence (service intron_variant; VEP missense_variant)" in t[1]["oncokb_difference"], t[1]["oncokb_difference"])\n    check("record of the third service compared", t[1]["mobidetails_differs_from_vep"] == "no" and\n          t[1]["mobidetails_assumed_transcript"] == "NM_1.1", t[1]["mobidetails_difference"])\n    check("nothing stated: not compared, with the reason", t[2]["oncokb_differs_from_vep"] == "not compared" and\n          "states no consequence" in t[2]["oncokb_difference"] and t[0]["mobidetails_differs_from_vep"] == "not compared",\n          t[2]["oncokb_difference"])\n    sent = " ".join(f"{m} {path} {body}" for m, path, h, body in seen)\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "service_assumed_v1", ".svcassumed.bak", EDITS))
