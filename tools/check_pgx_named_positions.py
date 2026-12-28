#!/usr/bin/env python3
"""
check_pgx_named_positions.py

Holds every row of assets/pgx_named_positions.tsv against dbSNP and ClinPGx.

  the frequency     of the effect allele: that of the population of the rules table
                    (assets/pgx_entry_rules.tsv) where it rests on enough alleles, else
                    that of the other one it names.

  place and bases   the chromosome, the position and the bases dbSNP gives the variant on
                    GRCh38. A row read as a single base has to agree in all of them; a row
                    of another reading may stand one base before the place of dbSNP (an
                    insertion or a deletion written with the base before it).
  the annotation    the clinical annotation named has the level the row states; its drugs
                    and the allele: at least one study of the annotation finds an
                    association for genotypes that all hold the allele, against genotypes
                    that do not all hold it; every genotype of stated_for is described with
                    the direction of the effect. A row without an allele: the annotation
                    named finds no significant association, or gives both homozygous
                    genotypes the same effect; or ClinPGx has no annotation for a drug of
                    the entry. A row whose source is a publication names no annotation: its
                    place, its bases and its frequency are held, its effect is not.

The answers are read from two folders (--dbsnp RS.json and frequency/RS.json,
--clinpgx rsRS.json). With
--fetch what is missing there is asked for once and kept: only the rs number leaves the
server. Exit status 1 when a row does not agree.
"""
import argparse
import csv
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

__version__ = "0.1.0"
DBSNP = "https://api.ncbi.nlm.nih.gov/variation/v0/refsnp/{n}"
CLINPGX = "https://api.clinpgx.org/v1/data/clinicalAnnotation?location.fingerprint=rs{n}&view=max"
FREQUENCY = "https://api.ncbi.nlm.nih.gov/variation/v0/refsnp/{n}/frequency"
# the populations of the frequencies of dbSNP (ALFA), by the number of their sample
POPULATIONS = {"South Asian": "SAMN10492702", "all populations": "SAMN10492705"}
NONE = ("not stated", "not applicable", "none")
NO_LINK = "no significant association"
DIRECTION = re.compile(r"\b(increased|decreased)\b")
# the drugs of an entry as its table writes them, and the words of ClinPGx for them
SAME = {"6-mercaptopurine": ["mercaptopurine"], "glucocorticoids": ["corticosteroid", "dexamethasone", "prednis"], "anthracyclines": ["anthracycline", "rubicin"],
        "pegaspargase": ["asparaginase", "pegaspargase"], "asparaginase": ["asparaginase", "pegaspargase"]}


def answer(folder, name, url, fetch):
    path = Path(folder) / name
    if not path.is_file():
        if not fetch:
            return None
        with urllib.request.urlopen(url, timeout=60) as got:
            path.write_bytes(got.read())
        time.sleep(1)
    return json.loads(path.read_text())


def place(record):
    """(chromosome, position, reference, alternates) of a variant on GRCh38."""
    for p in (record.get("primary_snapshot_data") or {}).get("placements_with_allele", []):
        on = p["placement_annot"]["seq_id_traits_by_assembly"]
        if on and on[0]["assembly_name"].startswith("GRCh38") and on[0]["is_chromosome"]:
            n = int(p["seq_id"].split(".")[0][3:])
            spdi = [a["allele"]["spdi"] for a in p["alleles"]]
            ref = spdi[0]["deleted_sequence"]
            return "chr" + {23: "X", 24: "Y"}.get(n, str(n)), spdi[0]["position"] + 1, ref, sorted({s["inserted_sequence"] for s in spdi} - {ref})
    return None


def frequency(record, allele, rules):
    """(frequency, population, number of alleles) of an allele, by the rules."""
    for population, least in ((rules["frequency_population"], int(rules["frequency_min_alleles"])), (rules["frequency_population_else"], 1)):
        for v in (record or {}).get("results", {}).values():
            for study in v["counts"].values():
                counts = study["allele_counts"].get(POPULATIONS[population], {})
                if sum(counts.values()) >= least:
                    return counts.get(allele, 0) / sum(counts.values()), population, sum(counts.values())
    return None


def check_frequency(row, record, rules):
    if row["effect_allele"] in NONE:
        return []
    got = frequency(record, row["effect_allele"], rules)
    if got is None:
        return ["dbSNP has no frequency of it"]
    said = (row["effect_frequency"], row["frequency_population"], row["frequency_alleles"])
    want = (f"{got[0]:.3f}", got[1], str(got[2]))
    return [] if said == want else [f"frequency {', '.join(said)}; by the rules {', '.join(want)}"]


def letters(text):
    return [set(g.strip()) for g in re.split(r"[+/,]", text or "") if re.fullmatch(r"\s*[ACGT]{1,2}\s*", g)]


def names_allele(annotation, allele):
    """Whether a study of the annotation that finds an association names the allele."""
    for study in annotation.get("variantAnnotations") or []:
        associated = study.get("isAssociated")
        if associated not in (True, "Associated with"):
            continue
        here, against = letters(study.get("alleleGenotype")), letters(study.get("comparison"))
        if here and all(allele in g for g in here) and not (against and all(allele in g for g in against)):
            return True
    return False


def check_row(row, entry, dbsnp, clinpgx):
    """What does not agree, as a list of sentences."""
    out = []
    got = place(dbsnp) if dbsnp else None
    if got is None:
        return ["dbSNP was not asked, or places it on no chromosome of GRCh38"]
    chrom, pos, ref, alts = got
    if row["reading"] == "single base":
        if (row["chrom"], row["pos"]) != (chrom, str(pos)):
            out.append(f"{row['chrom']}:{row['pos']}, dbSNP has {chrom}:{pos}")
        if row["ref"] != ref or sorted(row["alts"].split(",")) != alts or len(ref) != 1 or any(len(a) != 1 for a in alts):
            out.append(f"bases {row['ref']}>{row['alts']}, dbSNP has {ref}>{','.join(alts)}")
    elif row["reading"] in ("engine", "no caller"):
        if row["chrom"] != chrom or abs(int(row["pos"]) - pos) > 1:
            out.append(f"{row['chrom']}:{row['pos']}, dbSNP has {chrom}:{pos}")
        return out
    else:
        return out
    if row["source"] != "ClinPGx" and row["effect_allele"] not in NONE:
        if row["effect_allele"] not in [row["ref"]] + row["alts"].split(","):
            out.append(f"the allele {row['effect_allele']} is no base of the position")
        return out + ([f"the source is {row['source']}, and an annotation is named"] if row["annotation"] not in NONE else [])
    if clinpgx is None:
        return out + ["ClinPGx was not asked"]
    held = {str(a["id"]): a for a in clinpgx.get("data") or []} if clinpgx.get("status") == "success" else {}
    drugs = [w for d in re.split(r"[;/]", entry["drug_class"]) for w in SAME.get(d.strip(), [d.strip()])]

    def of_drugs(annotation):
        return any(w in c["name"].lower() for c in annotation.get("relatedChemicals") or [] for w in drugs)
    if row["annotation"] in NONE:
        mine = [i for i, a in held.items() if of_drugs(a)]
        return out + ([f"no annotation is named, ClinPGx has {', '.join(mine)} for a drug of the entry"] if mine else [])
    annotation = held.get(row["annotation"])
    if annotation is None:
        return out + [f"ClinPGx has no annotation {row['annotation']} of it"]
    if not of_drugs(annotation):
        out.append(f"annotation {row['annotation']} is for no drug of the entry")
    if str(annotation["levelOfEvidence"]["term"]) != row["level"]:
        out.append(f"level {row['level']}, the annotation has {annotation['levelOfEvidence']['term']}")
    texts = {g["allele"]: g["phenotype"] for g in annotation["allelePhenotypes"]}
    if row["effect_allele"] in NONE:
        first = [DIRECTION.findall(t) for a, t in texts.items() if len(set(a)) == 1]
        if not all(NO_LINK in t for t in texts.values()) and not (len(first) == 2 and first[0][-1:] == first[1][-1:]):
            out.append("no allele is stated, and the annotation finds an effect")
        return out
    if row["effect_allele"] not in [row["ref"]] + row["alts"].split(","):
        out.append(f"the allele {row['effect_allele']} is no base of the position")
    if not names_allele(annotation, row["effect_allele"]):
        out.append(f"no study of the annotation that finds an association names {row['effect_allele']}")
    way = row["effect"].split()[0]
    for genotype in row["stated_for"].split("|"):
        said = texts.get(genotype) or texts.get(genotype[::-1])
        if said is None or way not in DIRECTION.findall(said):
            out.append(f"the annotation does not give {genotype} an effect that is {way}")
        if row["effect_allele"] not in genotype:
            out.append(f"{genotype} does not hold {row['effect_allele']}")
    return out


def read(path):
    return list(csv.DictReader((ln for ln in open(path) if not ln.startswith("#")), delimiter="\t"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--positions", type=Path, default=Path("assets/pgx_named_positions.tsv"))
    ap.add_argument("--entries", type=Path, default=Path("assets/aWGS_AL_v2_pgx_entries.tsv"))
    ap.add_argument("--rules", type=Path, default=Path("assets/pgx_entry_rules.tsv"))
    ap.add_argument("--dbsnp", type=Path, required=True)
    ap.add_argument("--clinpgx", type=Path, required=True)
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    rules = {r["key"]: r["value"] for r in read(args.rules)}
    entries, bad, rows = {r["symbol"]: r for r in read(args.entries)}, 0, read(args.positions)
    for row in rows:
        n = row["rsid"][2:]
        if row["entry"] not in entries:
            said = ["no entry of the panel"]
        else:
            single = row["reading"] == "single base"
            said = check_row(row, entries[row["entry"]], answer(args.dbsnp, f"{n}.json", DBSNP.format(n=n), args.fetch),
                             answer(args.clinpgx, f"rs{n}.json", CLINPGX.format(n=n), args.fetch) if single else None)
            if single and row["effect_allele"] not in NONE:
                said += check_frequency(row, answer(args.dbsnp, f"frequency/{n}.json", FREQUENCY.format(n=n), args.fetch), rules)
        for text in said:
            print(f"{row['entry']} {row['rsid']}: {text}")
        bad += bool(said)
    print(f"check_pgx_named_positions: {len(rows)} rows, {sum(r['reading'] == 'single base' for r in rows)} read as a single base, "
          f"{sum(r['effect_allele'] not in NONE for r in rows)} with an effect allele; {bad} do not agree")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
