#!/usr/bin/env python3
"""
merge_variant_annotations.py

The annotated small-variant table: one row per record of the call file,
none removed, in the columns of the targeted pipeline
(patkarlab/nf-core-tspipe, bin/annotate.py at commit 1199a60), followed by
this pipeline's own columns.

Three annotations of the same records are merged:

  VEP      every transcript consequence of each record (--flag_pick), from
           which one is chosen as the targeted pipeline chooses it;
  ANNOVAR  its answers keyed by the record (bin/run_annovar_tables.py);
  CAVA     its description of the change on the MANE RefSeq transcript.

The consequence of a record
---------------------------
As in the targeted pipeline's _pick_csq:
  1. if any consequence of the record names a MANE Select transcript, only
     those are considered;
  2. the most severe consequence (the order of the severity table; of the
     terms of one consequence the most severe counts; a term that is not
     in the table ranks after every listed one);
  3. among equals, the one VEP flags as its own pick;
  4. among equals, the first in VEP's order.
Gene, Consequence, HGVSc, HGVSp, IMPACT, SIFT, PolyPhen, the frequencies,
MANE_SELECT, Canonical, HGVSg and Existing_variation are those of the chosen
consequence. VEP_Transcripts lists every transcript consequence of the
record as transcript|biotype|consequence|HGVSc|HGVSp|flags, joined by ";";
the flags are REPORTED (the chosen one), MANE:<accession>, CANONICAL and
PICK, joined by "+".

Columns of the callers
----------------------
VariantCaller_Count and Callers: the callers whose record is a call.
REF_COUNT, ALT_COUNT and VAF_pct come from one caller, the calling caller
with the most alternate reads (the first of the callers table among
equals): its alternate reads, its depth less these, and its own allele
fraction in per cent. Caller_Verdicts gives each calling caller's own
verdict; no rule reads it.

Columns that differ from the targeted pipeline by decision
----------------------------------------------------------
ClinVar is the classification of the ClinVar file that is joined by exact
allele (the column named in the rules table); ANNOVAR's classification
stands beside it in a column of its own. A missing value is the word of the
rules table, never an empty cell. The rows stand in the order of the call
file, so that the table can be indexed by position.

COSMIC_ID follows the targeted pipeline: ANNOVAR's cell when it begins with
one of the prefixes of the rules table, otherwise the identifiers with such
a prefix in VEP's existing variation, joined by "&".

Which column stands where is read from the column table; the names of
ANNOVAR's columns, the prefixes and the words are rows of the rules table.
No gene, caller, source or sample is named in this script.

Scripts this one imports: small_variant_assets.py
"""

import argparse
import csv
import gzip
import re
import sys
import urllib.parse
from collections import OrderedDict

from small_variant_assets import AssetError, Columns, Rules, Severity, read_table

__version__ = "0.2.0"

STEPS = ("callers", "joining", "annotation")
CALLER_FIELDS = "{caller}_{field}"
SOURCE_FIELDS = "{source}_{field}"
# Column of the table -> field of the chosen consequence of VEP.
VEP_FIELD = OrderedDict([
    ("Gene", "SYMBOL"), ("Consequence", "Consequence"), ("HGVSc", "HGVSc"),
    ("HGVSp", "HGVSp"), ("IMPACT", "IMPACT"), ("SIFT", "SIFT"), ("PolyPhen", "PolyPhen"),
    ("gnomAD_exome_AF", "gnomADe_AF"), ("gnomAD_genome_AF", "gnomADg_AF"),
    ("AF_1KG", "AF"), ("Max_AF", "MAX_AF"), ("MANE_SELECT", "MANE_SELECT"),
    ("Canonical", "CANONICAL"), ("HGVSg", "HGVSg"),
    ("Existing_variation", "Existing_variation"),
    ("Feature", "Feature"), ("BIOTYPE", "BIOTYPE"), ("EXON", "EXON"), ("INTRON", "INTRON"),
    ("Protein_position", "Protein_position"), ("Amino_acids", "Amino_acids"),
    ("MANE_PLUS_CLINICAL", "MANE_PLUS_CLINICAL"), ("Max_AF_Populations", "MAX_AF_POPS"),
])
CAVA_TAGS = ("CAVA_TRANSCRIPT", "CAVA_GENE", "CAVA_CSN", "CAVA_CLASS", "CAVA_SO",
             "CAVA_IMPACT", "CAVA_ALTANN", "CAVA_HGVSc", "CAVA_HGVSp", "CAVA_HGVSg")
CAVA_HGVS_TAGS = ("CAVA_HGVSc", "CAVA_HGVSp", "CAVA_HGVSg")
CAVA_COLUMN = OrderedDict([
    ("CAVA_CSN", "CAVA_CSN"), ("CAVA_HGVSc", "CAVA_HGVSc"), ("CAVA_HGVSp", "CAVA_HGVSp"),
    ("CAVA_Transcript", "CAVA_TRANSCRIPT"), ("CAVA_Class", "CAVA_CLASS"),
    ("CAVA_SO", "CAVA_SO"), ("CAVA_Impact", "CAVA_IMPACT"), ("CAVA_AltAnn", "CAVA_ALTANN"),
])


class MergeError(Exception):
    pass


def opened(path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)


def number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------- VEP --

def pick_consequence(blocks, fields, severity):
    """The consequence the row reports (see the head of the file)."""
    has_pick = "PICK" in fields
    has_mane = "MANE_SELECT" in fields
    indexed = list(enumerate(blocks))
    mane = [pair for pair in indexed
            if has_mane and str(pair[1].get("MANE_SELECT", "")).strip()]

    def key(pair):
        place, block = pair
        flagged = has_pick and str(block.get("PICK", "")).strip() == "1"
        return (severity.of(block.get("Consequence", "")), 0 if flagged else 1, place)

    return min(mane or indexed, key=key)[1]


def all_transcripts(blocks, picked):
    out = []
    for block in blocks:
        if str(block.get("Feature_type", "Transcript")) != "Transcript":
            continue
        flags = []
        if block is picked:
            flags.append("REPORTED")
        mane = str(block.get("MANE_SELECT", "")).strip()
        if mane:
            flags.append("MANE:" + mane)
        if str(block.get("CANONICAL", "")).strip() == "YES":
            flags.append("CANONICAL")
        if str(block.get("PICK", "")).strip() == "1":
            flags.append("PICK")
        values = [str(block.get(name, "")).replace("|", "/").replace(";", ",")
                  for name in ("Feature", "BIOTYPE", "Consequence", "HGVSc", "HGVSp")]
        out.append("|".join(values) + "|" + "+".join(flags))
    return ";".join(out)


# -------------------------------------------------------------------- CAVA --

# Two letters, "_", digits, ".", digits, with or without a second accession
# in brackets: the start of one HGVS description of CAVA.
ACCESSION = re.compile(r"^[A-Za-z]{2}_[0-9]+\.[0-9]+(\([^)]*\))?$")


def split_hgvs(value):
    """The descriptions of several transcripts are joined by ":", which
    also stands inside each: an accession opens a description and takes the
    next part with it."""
    tokens = value.split(":")
    items, place = [], 0
    while place < len(tokens):
        token = tokens[place]
        if ACCESSION.match(token) and place + 1 < len(tokens):
            items.append(token + ":" + tokens[place + 1])
            place += 2
        else:
            items.append(token)
            place += 1
    return items


def cava_blocks(info):
    """One dict per transcript CAVA describes for the record."""
    raw = info.get("CAVA_TRANSCRIPT", "")
    transcripts = [name for name in raw.split(":") if name and name != "."]
    count = len(transcripts)
    blocks = [{} for _ in transcripts]
    for tag in CAVA_TAGS:
        value = urllib.parse.unquote(info.get(tag, "") or "")
        if count <= 1:
            parts = [value]
        else:
            parts = split_hgvs(value) if tag in CAVA_HGVS_TAGS else value.split(":")
            if len(parts) != count:
                parts = [value] * count
        for place in range(count):
            blocks[place][tag] = parts[place]
    return transcripts, blocks


def without_version(accession):
    return str(accession or "").split(".")[0].strip()


def cava_pick(transcripts, blocks, vep):
    """The transcript of VEP's MANE Select, else VEP's transcript, else
    the first."""
    if not transcripts:
        return None
    for wanted in (without_version(vep.get("MANE_SELECT", "")),
                   without_version(vep.get("Feature", ""))):
        if not wanted:
            continue
        for place, name in enumerate(transcripts):
            if without_version(name) == wanted:
                return blocks[place]
    return blocks[0]


def protein_for_match(value, rules):
    text = urllib.parse.unquote(str(value or "")).strip()
    if rules.is_missing(text):
        return ""
    if ":" in text:
        text = text.rsplit(":", 1)[1]
    if text.startswith("p."):
        text = text[2:]
    return text.replace("(", "").replace(")", "")


def protein_match(vep_hgvsp, cava_hgvsp, rules):
    ours, theirs = protein_for_match(vep_hgvsp, rules), protein_for_match(cava_hgvsp, rules)
    if not ours or not theirs:
        return rules.value("annotation", "hgvsp_not_compared")
    if ours == theirs:
        return rules.value("annotation", "hgvsp_match")
    return rules.value("annotation", "hgvsp_differ")


def load_cava(path):
    """{(chrom, pos, ref, alt): {tag: value}} of the CAVA tags."""
    records = {}
    with opened(path) as handle:
        for line in handle:
            if line.startswith("#"):
                continue
            cells = line.rstrip("\n").split("\t")
            if len(cells) < 8:
                continue
            tags = {}
            for entry in cells[7].split(";"):
                name, equals, value = entry.partition("=")
                if equals and name in CAVA_TAGS:
                    tags[name] = value
            records[(cells[0], cells[1], cells[3], cells[4])] = tags
    return records


# ----------------------------------------------------------------- ANNOVAR --

def load_annovar(path, wanted):
    """{(chrom, pos, ref, alt): {column: cell}} of the wanted columns."""
    rows = {}
    with open(path, newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        try:
            names = next(reader)
        except StopIteration:
            raise MergeError("%s is empty" % path)
        for column in ("chrom", "pos", "ref", "alt"):
            if column not in names:
                raise MergeError("%s has no column %s" % (path, column))
        place = {name: number_ for number_, name in enumerate(names)}
        for role, column in wanted.items():
            if column not in place:
                raise MergeError("ANNOVAR's answer has no column %s (row annotation "
                                 "%s of the rules table)" % (column, role))
        for cells in reader:
            key = tuple(cells[place[c]] for c in ("chrom", "pos", "ref", "alt"))
            rows[key] = {column: cells[place[column]] for column in wanted.values()}
    return rows


def cosmic_identifier(annovar_cell, existing, prefixes):
    cell = str(annovar_cell or "").strip()
    if cell.upper().startswith(prefixes):
        return cell
    found = [token.strip() for token in str(existing or "").replace(",", "&").split("&")
             if token.strip().upper().startswith(prefixes)]
    return "&".join(found)


# ----------------------------------------------------------------- callers --

def caller_columns(info, callers, missing):
    """The columns of the callers of one record."""
    calling = [name for name in info.get("CALLED_BY", "").split(",")
               if name and name != "."]
    prefix = dict(callers)
    reads = []
    for name, _ in callers:
        if name not in calling:
            continue
        alt = number(info.get("%s_ALT" % prefix[name]))
        if alt is not None:
            reads.append((int(alt), name))
    row = {"VariantCaller_Count": info.get("N_CALLED", ""),
           "Callers": ",".join(calling),
           "Callers_With_Record": info.get("CALLERS", ""),
           "Caller_Verdicts": ",".join(
               "%s=%s" % (name, info.get("%s_FILTER" % prefix[name], missing))
               for name in calling if name in prefix),
           "REF_COUNT": "", "ALT_COUNT": "", "VAF_pct": "", "Counts_From": "",
           "Alt_Reads_Spread": ""}
    if reads:
        most = max(count for count, _ in reads)
        source = next(name for count, name in reads if count == most)
        depth = number(info.get("%s_DP" % prefix[source]))
        fraction = number(info.get("%s_AF" % prefix[source]))
        row["ALT_COUNT"] = str(most)
        row["Counts_From"] = source
        if depth is not None:
            row["REF_COUNT"] = str(max(int(depth) - most, 0))
        if fraction is not None:
            row["VAF_pct"] = str(round(fraction * 100, 2))
        elif depth:
            row["VAF_pct"] = str(round(most / depth * 100, 2))
        if len(reads) > 1:
            row["Alt_Reads_Spread"] = str(most - min(count for count, _ in reads))
    return row


def joining_note(info, rules):
    """The note in the targeted pipeline's form. The call file cannot
    hold a space, so the reads stand there as n_of_m; here as "n of m"."""
    if info.get("MNV_OF"):
        return "%s %s (%s)" % (rules.value("mnv", "joined_note_prefix"), info["MNV_OF"],
                               info.get("MNV_EVIDENCE", "").replace("_of_", " of "))
    if info.get("MNV_PARENT"):
        return "%s %s" % (rules.value("mnv", "component_note_prefix"), info["MNV_PARENT"])
    return ""


# ----------------------------------------------------------------- sources --

def population_columns(row, sources, defined):
    """The highest single-population frequency of each source with
    frequencies, the highest of all, and the status in words."""
    best = None
    by_group = OrderedDict()
    for source in sources:
        populations = [f for f in source["population_fields"].split(",") if f and f != "."]
        if not populations:
            continue
        prefix = source["prefix"]
        present = row.get("%s_%s" % (prefix, source["present_by"]), "") not in ("", ".")
        top, top_name = None, ""
        for field in populations:
            value = number(row.get("%s_%s" % (prefix, field)))
            if value is not None and (top is None or value > top):
                top, top_name = value, field
        row["%s_highest_population_AF" % prefix] = "" if top is None else repr(top)
        row["%s_highest_population" % prefix] = top_name
        if top is not None and (best is None or top > best):
            best = top
        verdict = row.get("%s_FILTER" % prefix, "")
        if not present:
            state = "absent"
        elif verdict in ("", ".", "PASS"):
            state = "listed"
        else:
            state = "fails its filter (%s)" % verdict
        covered = "%s_COVERED" % prefix
        if covered in defined and row.get(covered) != "yes":
            row[covered] = "no"
            state = "not looked up"
        by_group.setdefault(source["group"], []).append((source["member"], state))
    row["max_population_frequency"] = "" if best is None else repr(best)
    texts = []
    for group, members in by_group.items():
        if all(state == "absent" for _, state in members):
            texts.append("absent from %s %s" % (group, " and ".join(m for m, _ in members)))
        elif all(state == "not looked up" for _, state in members):
            texts.append("not assessed: outside the regions of the %s extract" % group)
        else:
            texts.append("%s: %s" % (group, "; ".join("%s %s" % pair for pair in members)))
    row["population_status"] = " | ".join(texts)


# -------------------------------------------------------------------- main --

def table_columns(columns, callers, sources, info_ids):
    """The columns of the annotated table in order: those of the column
    table that the callers, the joining and the annotation fill, with the
    two groups written out."""
    step = {row["column"]: row["written_by"] for row in columns.rows}
    names = []
    for column in columns.order("all_rows"):
        if step[column] not in STEPS:
            continue
        if column == CALLER_FIELDS:
            for _, prefix in callers:
                names += [name for name in info_ids if name.startswith(prefix + "_")]
        elif column == SOURCE_FIELDS:
            for source in sources:
                prefix = source["prefix"]
                names += [name for name in info_ids if name.startswith(prefix + "_")]
                if [f for f in source["population_fields"].split(",") if f and f != "."]:
                    names += ["%s_highest_population_AF" % prefix,
                              "%s_highest_population" % prefix]
        else:
            names.append(column)
    if len(set(names)) != len(names):
        twice = sorted({name for name in names if names.count(name) > 1})
        raise MergeError("a column stands twice: %s" % ", ".join(twice))
    return names


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Merge the callers' fields, VEP, ANNOVAR and CAVA into the "
                    "annotated small-variant table.")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--vep-vcf", required=True)
    ap.add_argument("--annovar", required=True, help="ANNOVAR's answers keyed by record")
    ap.add_argument("--annovar-tables", help="table of ANNOVAR's tables, for the head lines")
    ap.add_argument("--cava-vcf", required=True)
    ap.add_argument("--callers-table", required=True)
    ap.add_argument("--sources-table", required=True)
    ap.add_argument("--rules", required=True)
    ap.add_argument("--severity", required=True)
    ap.add_argument("--columns", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)

    try:
        rules = Rules(args.rules)
        severity = Severity(args.severity)
        columns = Columns(args.columns)
        missing = rules.value("missing", "value")
        _, caller_rows = read_table(args.callers_table, need=("caller", "prefix"))
        callers = [(row["caller"], row["prefix"]) for row in caller_rows]
        _, sources = read_table(args.sources_table,
                                need=("source", "prefix", "present_by", "population_fields",
                                      "group", "member"))
        prefixes = tuple(p.upper() for p in rules.values("annotation", "cosmic_prefix"))
        clinvar_column = rules.value("annotation", "clinvar_column")
        roles = ("annovar_clinvar_column", "annovar_cosmic_column", "annovar_rsid_column",
                 "annovar_gene_column", "annovar_consequence_column")
        wanted = OrderedDict((role, rules.value("annotation", role)) for role in roles)
        annovar = load_annovar(args.annovar, wanted)
        cava = load_cava(args.cava_vcf)

        info_ids, fields, notes = [], None, []
        rows = without_annovar = without_cava = without_vep = 0
        match_counts = OrderedDict()
        with opened(args.vep_vcf) as handle, open(args.out, "w", newline="") as out:
            writer = None
            for line in handle:
                if line.startswith("##"):
                    if line.startswith("##INFO=<ID=CSQ"):
                        fields = line.split("Format: ", 1)[1].rstrip('">\n').split("|")
                    elif line.startswith("##INFO=<ID="):
                        info_ids.append(line.split("ID=", 1)[1].split(",", 1)[0])
                    elif line.startswith(("##variant_source=", "##VEP=", "##source=")):
                        notes.append(line[2:].rstrip("\n"))
                    continue
                if line.startswith("#"):
                    if fields is None:
                        raise MergeError("%s has no VEP annotation (CSQ)" % args.vep_vcf)
                    absent = [f for f in ("Consequence", "PICK") if f not in fields]
                    if absent:
                        raise MergeError("VEP fields missing: %s" % ", ".join(absent))
                    if clinvar_column not in info_ids:
                        raise MergeError("the call file has no field %s (row annotation "
                                         "clinvar_column of the rules table)" % clinvar_column)
                    present = [s for s in sources
                               if "%s_%s" % (s["prefix"], s["present_by"]) in info_ids]
                    names = table_columns(columns, callers, present, info_ids)
                    for note in notes:
                        out.write("# %s\n" % note)
                    if args.annovar_tables:
                        _, listed = read_table(args.annovar_tables,
                                               need=("table", "kind", "file", "bytes",
                                                     "last_changed"))
                        for row in listed:
                            out.write("# ANNOVAR table %s (%s): %s, %s bytes, last changed %s\n"
                                      % (row["table"], row["kind"], row["file"], row["bytes"],
                                         row["last_changed"]))
                    out.write("# merge_variant_annotations.py %s; one row per record, none "
                              "removed; the consequence is that of a MANE Select transcript "
                              "when VEP names one, then the most severe, then VEP's own pick, "
                              "then VEP's order\n" % __version__)
                    writer = csv.DictWriter(out, fieldnames=names, delimiter="\t",
                                            lineterminator="\n", extrasaction="ignore")
                    writer.writeheader()
                    defined = set(info_ids)
                    continue
                cells = line.rstrip("\n").split("\t")
                if len(cells) < 8:
                    raise MergeError("a record of %s has fewer than eight cells" % args.vep_vcf)
                chrom, pos, ref, alt = cells[0], cells[1], cells[3], cells[4]
                key = (chrom, pos, ref, alt)
                info, blocks = {}, []
                for entry in cells[7].split(";"):
                    name, equals, value = entry.partition("=")
                    if name == "CSQ":
                        blocks = [dict(zip(fields, block.split("|")))
                                  for block in value.split(",")]
                    else:
                        info[name] = value if equals else "yes"
                row = dict(info)
                row.update({"Sample": args.sample, "Chr": chrom, "Start": pos,
                            "End": str(int(pos) + max(len(ref), 1) - 1),
                            "Ref": ref, "Alt": alt})
                row.update(caller_columns(info, callers, missing))
                row["MNV_Note"] = joining_note(info, rules)

                vep = pick_consequence(blocks, fields, severity) if blocks else {}
                answers = annovar.get(key)
                if not blocks:
                    without_vep += 1
                if answers is None:
                    without_annovar += 1
                    answers = {}
                for column, field in VEP_FIELD.items():
                    row[column] = vep.get(field, "")
                # ANNOVAR's gene and consequence only when VEP gave the record nothing
                if not blocks:
                    row["Gene"] = answers.get(wanted["annovar_gene_column"], "")
                    row["Consequence"] = answers.get(wanted["annovar_consequence_column"], "")
                row["VEP_Transcripts"] = all_transcripts(blocks, vep)
                row["ClinVar"] = info.get(clinvar_column, "")
                row["ClinVar_ANNOVAR"] = answers.get(wanted["annovar_clinvar_column"], "")
                row["COSMIC_ANNOVAR"] = answers.get(wanted["annovar_cosmic_column"], "")
                row["COSMIC_ID"] = cosmic_identifier(row["COSMIC_ANNOVAR"],
                                                     vep.get("Existing_variation", ""), prefixes)
                rsid = wanted["annovar_rsid_column"]
                row["rsID"] = (answers[rsid] if rsid in answers
                               else vep.get("Existing_variation", ""))

                tags = cava.get(key)
                if tags is None:
                    raise MergeError("CAVA wrote no record for %s:%s %s>%s"
                                     % (chrom, pos, ref, alt))
                transcripts, described = cava_blocks(tags)
                block = cava_pick(transcripts, described, vep)
                if block is None:
                    without_cava += 1
                    block = {}
                for column, tag in CAVA_COLUMN.items():
                    row[column] = block.get(tag, "")
                row["CAVA_HGVSp_Match"] = protein_match(vep.get("HGVSp", ""),
                                                        row["CAVA_HGVSp"], rules)
                match_counts[row["CAVA_HGVSp_Match"]] = \
                    match_counts.get(row["CAVA_HGVSp_Match"], 0) + 1

                population_columns(row, present, defined)
                for name in names:
                    if row.get(name, "") in ("", None):
                        row[name] = missing
                writer.writerow(row)
                rows += 1
            if writer is None:
                raise MergeError("%s has no header line" % args.vep_vcf)
        if rows != len(cava):
            raise MergeError("%d records in the VEP file, %d in CAVA's" % (rows, len(cava)))
    except (MergeError, AssetError, OSError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    print("[merge_variant_annotations] %d rows; without a consequence of VEP %d, without a "
          "row of ANNOVAR %d, without a description of CAVA %d; protein change VEP against "
          "CAVA: %s"
          % (rows, without_vep, without_annovar, without_cava,
             ", ".join("%s %d" % pair for pair in match_counts.items()) or "none"),
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
