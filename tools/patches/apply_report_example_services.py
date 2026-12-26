#!/usr/bin/env python3
"""
The constructed example of the report gets what the outside services say of
the rows of its clinical table.

  tools/make_report_example.py
    - made_up_description: the genomic description of a made-up variant in
      the form VariantValidator writes it, on an accession no sequence has;
      the three places that wrote "chrN:g." now write it, since the step
      that asks the services reads only a description of that form.
    - made_up_answers: answers in the form each of the four services gives,
      for some rows of the clinical table, with a row of each service that
      has no record and rows that are left out.
    - make_services: the answers are written as the answers kept for the
      case and the step of the pipeline (bin/report_variant_services.py) is
      run on them with nothing sent, so the example holds what a run
      publishes: the answers file, the status table and one file of kept
      answers per service. Addresses in the made-up answers stand for the
      addresses real answers hold; the report keeps them without scheme.
    - main calls it after the variants and prints its counts.

Usage:
  python3 tools/patches/apply_report_example_services.py --check
  python3 tools/patches/apply_report_example_services.py
  python3 tools/patches/apply_report_example_services.py --revert
"""

import sys

import patchlib

EDITS = {
    'tools/make_report_example.py': [
        (
            'of the case and a made-up table of four genes.\n',
            'of the case and a made-up table of four genes.\n'
            '\n'
            'What the outside services say of the rows of the clinical table is made up\n'
            'in the form each service answers in, and handed to the step of the pipeline\n'
            '(bin/report_variant_services.py) as the answers kept for the case. The step\n'
            'is told to send nothing; it writes the answers file the report reads, the\n'
            'status line of each service and the answers kept per service.\n',
        ),
        (
            '    genomic = f"{chrom}:g.{pos}{ref}>{alt}"\n',
            '    genomic = made_up_description(chrom, f"{pos}{ref}>{alt}")\n',
        ),
        (
            '        VV_HGVSg="chr2:g.50320000G>A", VV_Valid="True", VV_Version="made up", VVTA_Version="made up",\n',
            '        VV_HGVSg=made_up_description("chr2", "50320000G>A"), VV_Valid="True", VV_Version="made up",\n'
            '        VVTA_Version="made up",\n',
        ),
        (
            '        VV_HGVSg=f"chr8:g.{40_320_001}_{40_320_000 + length}dup", VV_Valid="True",\n',
            '        VV_HGVSg=made_up_description("chr8", f"{40_320_001}_{40_320_000 + length}dup"), VV_Valid="True",\n',
        ),
        (
            '# The genes of the made-up panel with a role in germline predisposition, in\n',
            'def made_up_description(chrom, change):\n'
            '    """A genomic description in the form VariantValidator writes, on a\n'
            '    made-up accession of the made-up genome: no sequence has version 99."""\n'
            '    name = chrom[3:]\n'
            '    return f"NC_{({\'X\': 23, \'Y\': 24}.get(name) or int(name)):06d}.99:g.{change}"\n'
            '\n'
            '\n'
            '# What the outside services say of the rows of the clinical table is made\n'
            '# up too: nothing is asked. The answers below are in the form each service\n'
            '# gives; the step of the pipeline (bin/report_variant_services.py) is handed\n'
            '# them as the cache of the case and told to send nothing, so that a row the\n'
            '# cache holds reads an answer or "no record", and any other row "not\n'
            '# assessed" with the reason. The minute every answer is said to be of.\n'
            'SERVICE_MINUTE = "2026-12-24 09:00 UTC"\n'
            'SERVICE_CLASSES = ("Pathogenic", "Likely_pathogenic", "Uncertain_significance",\n'
            '                   "Likely_benign", "Benign")\n'
            'SERVICE_TIERS = ("9#Tier_II_potential", "11#Tier_I_strong", "5#Tier_III_Uncertain",\n'
            '                 "2#Tier_IV_benign")\n'
            'SERVICE_EFFECTS = (("Oncogenic", "Gain-of-function", True), ("Likely Oncogenic", "Likely Loss-of-function", False),\n'
            '                   ("Unknown", "Unknown", False), ("Likely Neutral", "Likely Neutral", False))\n'
            '\n'
            '\n'
            'def made_up_answers(rows):\n'
            '    """{service: {key: (found, answer)}} for the rows of the clinical table\n'
            '    (dicts with Chr, Start, Ref, Alt, Gene, VV_HGVSg). Of every service\n'
            '    some rows are left out, and one has no record."""\n'
            '    out = {"GeneBe": {}, "CancerVar": {}, "OncoKB": {}, "MobiDetails": {}}\n'
            '    for n, row in enumerate(rows):\n'
            '        key = ":".join(str(row[c]) for c in ("Chr", "Start", "Ref", "Alt"))\n'
            '        bases = set(row["Ref"] + row["Alt"]) <= set("ACGT")\n'
            '        if bases and n % 7 != 6:\n'
            '            out["GeneBe"][key] = (True, {\n'
            '                "chr": row["Chr"][3:], "pos": int(row["Start"]), "ref": row["Ref"], "alt": row["Alt"],\n'
            '                "gene_symbol": row["Gene"], "effect": "made_up_effect",\n'
            '                "acmg_classification": SERVICE_CLASSES[n % len(SERVICE_CLASSES)],\n'
            '                "acmg_criteria": ("PVS1,PM2", "PM2,PP3", "PM2", "BP4,BP7", "BA1")[n % 5],\n'
            '                "acmg_score": (10, 6, 2, -3, -8)[n % 5],\n'
            '                "clinvar_classification": None if n % 3 else "Conflicting classifications (made up)",\n'
            '                "clinvar_disease": None if n % 3 else "made-up disease",\n'
            '                "clinvar_review_status": None if n % 3 else "criteria provided, conflicting (made up)",\n'
            '                "gnomad_exomes_af": None if n % 4 == 0 else round(0.00001 * (n + 1), 8),\n'
            '                "gnomad_genomes_af": None if n % 4 == 0 else round(0.00002 * (n + 1), 8),\n'
            '                "revel_score": round(0.05 + 0.07 * (n % 13), 3) if n % 2 == 0 else None,\n'
            '                "alphamissense_prediction": ("Pathogenic", None, "Benign", "Ambiguous")[n % 4],\n'
            '                "spliceai_max_score": round(0.01 * (n % 9), 2)})\n'
            '        if bases and n < 10:\n'
            '            out["CancerVar"][key] = (False, {}) if n == 8 else (True, dict(\n'
            '                {"Cancervar": SERVICE_TIERS[n % len(SERVICE_TIERS)], "Build": "hg38",\n'
            '                 "Gene": row["Gene"], "OPAI": round(0.95 - 0.11 * (n % 8), 2)},\n'
            '                **{f"CBP_{i}": (n + i) % 3 for i in range(1, 13)}))\n'
            '        if bases and n % 3 != 2:\n'
            '            status, effect, hotspot = SERVICE_EFFECTS[n % len(SERVICE_EFFECTS)]\n'
            '            treatments = [] if n % 4 else [\n'
            '                {"drugs": [{"drugName": "Made-up drug A"}, {"drugName": "Made-up drug B"}],\n'
            '                 "level": "LEVEL_1", "pmids": ["10000001", "10000002"],\n'
            '                 "levelAssociatedCancerType": {"mainType": {"name": "Made-up leukaemia"}},\n'
            '                 "description": "A made-up treatment, described at https://example.org/made-up/treatment."},\n'
            '                {"drugs": [{"drugName": "Made-up drug C"}], "level": "LEVEL_R1", "pmids": ["10000003"],\n'
            '                 "levelAssociatedCancerType": {"mainType": {"name": "Made-up leukaemia"}}}]\n'
            '            out["OncoKB"][key] = (True, {\n'
            '                "query": {"hugoSymbol": row["Gene"]}, "geneExist": True, "variantExist": n % 4 == 0,\n'
            '                "oncogenic": status, "mutationEffect": {"knownEffect": effect, "description": "made up"},\n'
            '                "hotspot": hotspot, "vus": status == "Unknown",\n'
            '                "highestSensitiveLevel": "LEVEL_1" if treatments else None,\n'
            '                "highestResistanceLevel": "LEVEL_R1" if treatments else None,\n'
            '                "highestDiagnosticImplicationLevel": "LEVEL_Dx2" if n % 4 == 1 else None,\n'
            '                "highestPrognosticImplicationLevel": None, "treatments": treatments,\n'
            '                "variantSummary": f"A made-up sentence on this variant of {row[\'Gene\']}: {status.lower()}.",\n'
            '                "dataVersion": "made up"})\n'
            '        if row["VV_HGVSg"].startswith("NC_") and n % 2 == 0:\n'
            '            number = 7000 + n\n'
            '            out["MobiDetails"][key] = (False, {\n'
            '                "mobidetails_warning": "made up: the variant is not in the made-up collection"}) \\\n'
            '                if n == 4 else (True, {\n'
            '                    "mobidetails_id": number, "url": f"https://example.org/made-up/variant/{number}",\n'
            '                    "record": {\n'
            '                        "gene": {"symbol": row["Gene"], "isOncogene": n % 4 == 0,\n'
            '                                 "isTumorSuppressor": n % 4 == 2, "clingenCriteriaSpec": None},\n'
            '                        "nomenclatures": {"hg38gName": row["VV_HGVSg"], "cName": "made up"},\n'
            '                        "VCF": {"hg38": f"{row[\'Chr\'][3:]}-{row[\'Start\']}-{row[\'Ref\']}-{row[\'Alt\']}"},\n'
            '                        "frequenciesDatabases": {\n'
            '                            "clinvarClinsig": "No match in the made-up ClinVar", "clinvarClinRevStat": None,\n'
            '                            "gnomADv4Exome": f"{0.0001 * (n + 1):.4f}", "gnomADv4Genome": "No match in gnomADv4 Genome",\n'
            '                            "dbSNPrsid": f"rs{900000 + n}"},\n'
            '                        "overallPredictions": {"caddPhred": f"{12 + n}.50", "mpaImpact": "Moderate missense",\n'
            '                                               "mpaScore": 6 + n % 3},\n'
            '                        "missensePredictions": {"revelScore": round(0.2 + 0.05 * n, 3), "revelPred": "Damaging",\n'
            '                                                "amScore": round(0.3 + 0.04 * n, 3), "amPred": "Ambiguous"},\n'
            '                        "splicingPredictions": {"spliceai_DS_AG": "0.00", "spliceai_DS_AL": f"{0.01 * n:.2f}",\n'
            '                                                "spliceai_DS_DG": "0.02", "spliceai_DS_DL": "0.00"},\n'
            '                        "positions": {"segmentStartType": "exon", "segmentStartNumber": 2 + n,\n'
            '                                      "variantLocation": "exon"},\n'
            '                        "admin": {"creationDate": "2026-12-24", "seeAlso": "https://example.org/made-up/help"}}})\n'
            '    return out\n'
            '\n'
            '\n'
            'def make_services(work, python):\n'
            '    """What the outside services say of the rows of the clinical table: the\n'
            '    answers file the report reads, the status line of each service and the\n'
            '    answers kept per service, written by the step of the pipeline\n'
            '    (bin/report_variant_services.py) from a made-up cache. Returns the\n'
            '    number of rows of the clinical table and how many of the states\n'
            '    "answer", "no record" and "not assessed" the file holds."""\n'
            '    import report_variant_services as step\n'
            '    from small_variant_assets import Rules\n'
            '    assets = REPO / "assets"\n'
            '    name = work / "published" / "hg38" / "calls" / "small_variants" / CASE / f"{CASE}.small_variants.pass.tsv"\n'
            '    rows = step.read_table(name, ["Chr", "Start", "Ref", "Alt", "Gene", "VV_HGVSg"])\n'
            '    scratch = work / "reads" / "services"\n'
            '    scratch.mkdir(parents=True)\n'
            '    for service, answers in made_up_answers(rows).items():\n'
            '        cache = step.Cache(service)\n'
            '        cache.entries = {key: {"found": found, "fetched_at": SERVICE_MINUTE, "answer": answer}\n'
            '                         for key, (found, answer) in answers.items()}\n'
            '        cache.write(scratch)\n'
            '    out = work / "published" / "annotation_cache" / CASE\n'
            '    out.mkdir(parents=True)\n'
            '    services = step.read_services(assets / "small_variant_services.tsv")\n'
            '    run([python, str(REPO / "bin" / "report_variant_services.py"),\n'
            '         "--table", str(name.relative_to(work)),\n'
            '         "--services", str(assets / "small_variant_services.tsv"),\n'
            '         "--service-rules", str(assets / "small_variant_service_rules.tsv"),\n'
            '         "--rules", str(assets / "small_variant_rules.tsv"),\n'
            '         "--cache-in", str(scratch.relative_to(work)),\n'
            '         "--cache-out", str(out.relative_to(work)),\n'
            '         "--offline",\n'
            '         "--out-answers", str((out / f"{CASE}.variant_services.json").relative_to(work)),\n'
            '         "--out-status", str((out / f"{CASE}.variant_services.status.tsv").relative_to(work))]\n'
            '        + [part for row in services for part in ("--parameter", f"{row[\'parameter\']}=true")],\n'
            '        cwd=work, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))\n'
            '    shutil.rmtree(scratch)\n'
            '    held = json.loads((out / f"{CASE}.variant_services.json").read_text())\n'
            '    words = Rules(assets / "small_variant_service_rules.tsv")\n'
            '    states = [entry["state"] for entries in held["variants"].values() for entry in entries.values()]\n'
            '    counted = [states.count(words.value("services", key)) for key in ("state_answer", "state_no_record")]\n'
            '    return len(held["variants"]), counted[0], counted[1], len(states) - sum(counted)\n'
            '\n'
            '\n'
            '# The genes of the made-up panel with a role in germline predisposition, in\n',
        ),
        (
            '    variants, variant_rows = make_variants(work, python)\n',
            '    variants, variant_rows = make_variants(work, python)\n'
            '    service_rows, service_answers, service_none, service_not = make_services(work, python)\n',
        ),
        (
            'with {pictures} pictures; small variants {variants} in the clinical table of {variant_rows}; methylation classifiers {classifiers}; "\n',
            'with {pictures} pictures; small variants {variants} in the clinical table of {variant_rows}; "\n'
            '          f"outside services over {service_rows} rows: {service_answers} answers, {service_none} with no record, "\n'
            '          f"{service_not} not assessed; methylation classifiers {classifiers}; "\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_example_services_v1', '.report_example_services.bak', EDITS))
