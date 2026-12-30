#!/usr/bin/env python3
"""
pgx_table.py

The pharmacogenomics table of one sample: one row per entry of the panel's
pharmacogenomic entries table, and one row per allele class of the pending
table. Every value that belongs to a gene comes from a table; no gene, allele
or drug is named in this script.

A row of an entry reads, in this order of precedence:

  no caller        the engine's report has no call of its own for the entry:
                   the text 'no_caller' of the rules table
  not assessed     - the mean depth over the sub-panel is below
                     subpanel_min_depth_any, or below
                     subpanel_min_depth:<class> for the class of the entry;
                   - the mean depth over the entry's gene interval is below
                     gene_min_depth:<class> (gene_min_depth:other when the
                     class has no value of its own);
                   - an allele-defining position of the entry is a no call
                     (pgx_prepare_calls.py): the positions are listed;
                   - the engine returned no diplotype
  a result         the diplotype(s) and phenotype(s) as the engine gives
                   them, its phase flags, the function of each allele

An entry the sample is read as having one copy of (bin/sex_table.py: on the X
chromosome outside the regions present twice in either sex, sample with one
X) has single_x_min_depth of the rules table as its gene gate, as
pgx_prepare_calls.py has it for its positions, and its result is one allele,
written with the word hemizygous. Sex and where it was read from (the sample
sheet, otherwise depth) are on every row; column copies says what the entry
was read as. An entry on the X chromosome in a sample whose sex is not
determined is read as present twice, and the column says so.

The class that sets the gates is the class of the panel design. The class in
force (column reporting_class) differs from it only for the entries of the
overrides table, whose reason is then shown.

Every row carries, word for word from the rules table: the status, the note
of its class, the statement on origin, and the note on copy number. The row
of an entry names the allele classes of the pending table that belong to it,
and the statement on phase of each pair of the pairs table
(pgx_prepare_calls.py). No cell is empty: a cell without a value is '.'.

Depth files are 'samtools bedcov' tables (BED columns, then the sum of the
per-base depths); the mean is that sum over the length. The gates use
--gene-depth and --subpanel-depth (the alignment and intervals of the run
acceptance). --call-gene-depth, when given, is the same measure on the
alignment the calls are made on; it is shown beside the first
(gene_mean_depth_calls) and gates nothing. The two sources are named in the
notes at the top of the table.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import sex_table

__version__ = "0.3.0"
EMPTY = "."
# The marks of a web page that the engine writes into its messages.
MARKUP = re.compile(r"</?[a-zA-Z][^<>]*>")
COLUMNS = ["sample", "entry", "row_type", "allele_class", "drug_class", "reporting_class", "reporting_class_design",
           "class_note", "class_reason", "diplotype", "phenotype", "activity_score", "allele_function",
           "not_assessed_reason", "engine_phased", "engine_effectively_phased", "phase_statement",
           "gene_mean_depth", "gene_min_depth", "gene_mean_depth_calls", "subpanel_mean_depth", "subpanel_min_depth",
           "copies", "sex", "sex_source",
           "positions_defining", "positions_variant", "positions_reference", "positions_no_call",
           "no_call_positions", "pending_allele_classes", "status", "origin_note", "copy_number_note",
           "engine", "engine_version", "engine_data_version", "allele_definition_date", "engine_notes",
           "key_variants", "evidence"]


class TableError(Exception):
    pass


def read_tsv(path, need):
    rows = [ln.rstrip("\n") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    if not rows:
        raise TableError(f"{path}: empty")
    header = rows[0].split("\t")
    for c in need:
        if c not in header:
            raise TableError(f"{path}: column '{c}' missing")
    return [dict(zip(header, (ln.split("\t") + [""] * len(header))[:len(header)])) for ln in rows[1:]]


def mean_depths(path):
    """name -> mean depth, and the mean over all lines, of a bedcov table."""
    by_name, total, length = {}, 0.0, 0
    for ln in open(path):
        if not ln.strip() or ln.startswith("#"):
            continue
        c = ln.rstrip("\n").split("\t")
        span, depth_sum = int(c[2]) - int(c[1]), float(c[-1])
        total += depth_sum
        length += span
        for name in (c[3].split(",") if len(c) > 4 else []):
            s, n = by_name.get(name, (0.0, 0))
            by_name[name] = (s + depth_sum, n + span)
    if not length:
        raise TableError(f"{path}: no interval")
    return {k: s / n for k, (s, n) in by_name.items() if n}, total / length


def gate(rules, key, cls):
    v = rules.get(f"{key}:{cls}", rules.get(f"{key}:other"))
    return None if v is None else float(v)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--entries-table", required=True, type=Path)
    ap.add_argument("--overrides-table", required=True, type=Path)
    ap.add_argument("--rules-table", required=True, type=Path)
    ap.add_argument("--pending-table", required=True, type=Path)
    ap.add_argument("--positions", required=True, type=Path, help="positions table of pgx_prepare_calls.py")
    ap.add_argument("--pairs", required=True, type=Path, help="pairs table of pgx_prepare_calls.py")
    ap.add_argument("--sex-table", required=True, type=Path, help="the one-line table of sample_sex.py")
    ap.add_argument("--gene-depth", required=True, type=Path, help="bedcov table over the entries' gene intervals")
    ap.add_argument("--subpanel-depth", required=True, type=Path, help="bedcov table over the sub-panel")
    ap.add_argument("--call-gene-depth", type=Path,
                    help="bedcov table over the gene intervals on the alignment the calls are made on")
    ap.add_argument("--depth-source", help="what --gene-depth and --subpanel-depth were measured on (for the notes)")
    ap.add_argument("--call-depth-source", help="what --call-gene-depth was measured on (for the notes)")
    ap.add_argument("--engine-report", required=True, type=Path, help="the engine's report (JSON)")
    ap.add_argument("--engine-version", required=True, help="version as the engine reports it")
    ap.add_argument("--definitions", type=Path, help="TSV: gene, allele_definition_date (as the engine's data give it)")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        rules = {r["key"]: r["value"] for r in read_tsv(args.rules_table, ("key", "value"))}
        for need in ("engine", "subpanel_min_depth_any", "single_x_min_depth", "status", "origin_note",
                     "copy_number_note", "no_caller", "pending"):
            if not rules.get(need):
                raise TableError(f"{args.rules_table}: '{need}' missing")
        entries = read_tsv(args.entries_table, ("symbol", "drug_class", "reporting_class", "key_variants", "evidence",
                                                "hg38_chrom", "hg38_start", "hg38_end"))
        try:
            sex = sex_table.read(args.sex_table)
        except sex_table.SexTableError as exc:
            raise TableError(str(exc))
        single_gate = float(rules["single_x_min_depth"])
        overrides = {r["entry"]: r for r in read_tsv(args.overrides_table, ("entry", "reporting_class", "reason"))}
        pending = {}
        for r in read_tsv(args.pending_table, ("entry", "allele_class")):
            pending.setdefault(r["entry"], []).append(r["allele_class"])
        known = {e["symbol"] for e in entries}
        for name, table in (("overrides", overrides), ("pending", pending)):
            stray = sorted(set(table) - known)
            if stray:
                raise TableError(f"{name} table: not an entry of the panel: {', '.join(stray)}")
        positions = {}
        for r in read_tsv(args.positions, ("entry", "chrom", "pos", "id", "role", "state", "reason", "depth",
                                           "copies")):
            positions.setdefault(r["entry"], []).append(r)
        pairs = {}
        for r in read_tsv(args.pairs, ("entry", "variant_a", "variant_b", "statement")):
            pairs.setdefault(r["entry"], []).append(f"{r['variant_a']} with {r['variant_b']}: {r['statement']}")
        gene_depth, _ = mean_depths(args.gene_depth)
        _, sub_depth = mean_depths(args.subpanel_depth)
        call_depth = mean_depths(args.call_gene_depth)[0] if args.call_gene_depth else {}
        report = json.loads(args.engine_report.read_text())
        genes = report.get("genes", {})
        dates = {}
        if args.definitions:
            dates = {r["gene"]: r["allele_definition_date"]
                     for r in read_tsv(args.definitions, ("gene", "allele_definition_date"))}
        any_floor = float(rules["subpanel_min_depth_any"])
        rows = []
        for e in entries:
            name, design = e["symbol"], e["reporting_class"]
            ov = overrides.get(name)
            cls = ov["reporting_class"] if ov else design
            g = genes.get(name)
            called = bool(g) and g.get("callSource") == "MATCHER"
            defining = [p for p in positions.get(name, []) if p["role"] == "allele-defining"] if called else []
            no_call = [p for p in defining if p["state"] == "no call"]
            depth = gene_depth.get(name)
            g_gate, s_gate = gate(rules, "gene_min_depth", design), gate(rules, "subpanel_min_depth", design)
            s_need = max(x for x in (any_floor, s_gate) if x is not None)
            # Copies of the entry in this sample; not determined is read as two.
            read_as = sex_table.copies(sex, e["hg38_chrom"], e["hg38_start"], e["hg38_end"], "hg38")
            single = read_as == "1"
            if single:
                g_gate = single_gate
                copies_text = (f"1: one {sex['x_chromosome']} in this sample; gate {single_gate:g}, "
                               f"genotype written as hemizygous")
            elif read_as == "2":
                copies_text = "2"
            else:
                copies_text = "not determined: read as 2, the sex of the sample is not determined"
            stray = sorted({p["copies"] for p in positions.get(name, [])} - {"1" if single else "2"})
            if stray:
                raise TableError(f"{name}: the positions table reads its positions as {', '.join(stray)} "
                                 f"cop(ies), the sex table as {'1' if single else '2'}")
            base = {
                "sample": args.sample, "entry": name, "drug_class": e["drug_class"], "reporting_class": cls,
                "reporting_class_design": design, "class_note": rules.get(f"class_note:{cls}", ""),
                "class_reason": ov["reason"] if ov else "",
                "gene_mean_depth": "" if depth is None else f"{depth:.1f}",
                "gene_min_depth": "" if g_gate is None else f"{g_gate:g}",
                "gene_mean_depth_calls": f"{call_depth[name]:.1f}" if name in call_depth else "",
                "subpanel_mean_depth": f"{sub_depth:.1f}", "subpanel_min_depth": f"{s_need:g}",
                "copies": copies_text, "sex": sex["sex"], "sex_source": sex["sex_source"],
                "status": rules["status"], "origin_note": rules["origin_note"],
                "copy_number_note": rules["copy_number_note"],
                "engine": rules["engine"], "engine_version": args.engine_version,
                "engine_data_version": report.get("dataVersion", ""),
                "key_variants": e["key_variants"], "evidence": e["evidence"],
            }
            row = dict(base, row_type="entry", phase_statement=" | ".join(pairs.get(name, [])),
                       pending_allele_classes="; ".join(
                           f"{c}: pending validation, a result without it is not a negative one"
                           for c in pending.get(name, [])))
            reason = ""
            if not called:
                row["diplotype"] = row["phenotype"] = rules["no_caller"]
                row["engine"] = row["engine_version"] = row["engine_data_version"] = ""
            else:
                row.update(positions_defining=str(len(defining)),
                           positions_variant=str(sum(p["state"] == "variant" for p in defining)),
                           positions_reference=str(sum(p["state"] == "reference" for p in defining)),
                           positions_no_call=str(len(no_call)),
                           no_call_positions="; ".join(f"{p['chrom']}:{p['pos']} {p['id']} ({p['reason']})"
                                                       for p in no_call),
                           engine_phased="yes" if g.get("phased") else "no",
                           engine_effectively_phased="yes" if g.get("effectivelyPhased") else "no",
                           allele_definition_date=dates.get(name, ""),
                           engine_notes=" | ".join(" ".join(MARKUP.sub(" ", str(m.get("message", ""))).split())
                                                   for m in g.get("messages", [])))
                dips = g.get("sourceDiplotypes", [])
                labels = [d.get("label", "") for d in dips]
                if single and any(d.get("allele2") for d in dips):
                    raise TableError(f"{name}: the engine returned two alleles for an entry the sample has one "
                                     f"copy of; its call file must give one allele at every position")
                if sub_depth < any_floor:
                    reason = (f"mean depth over the sub-panel {sub_depth:.1f} below {any_floor:g}: "
                              f"no pharmacogenomic result")
                elif s_gate is not None and sub_depth < s_gate:
                    reason = (f"mean depth over the sub-panel {sub_depth:.1f} below {s_gate:g}: "
                              f"no result of the class {design}")
                elif depth is None:
                    reason = "depth over the gene interval was not measured"
                elif g_gate is not None and depth < g_gate:
                    reason = f"mean depth over the gene interval {depth:.1f} below {g_gate:g}"
                elif no_call:
                    reason = (f"{len(no_call)} of {len(defining)} allele-defining positions without a call "
                              f"(listed in no_call_positions)")
                elif not labels or any("Unknown" in x for x in labels):
                    reason = "the engine returned no diplotype"
                if reason:
                    row["diplotype"] = row["phenotype"] = "not assessed"
                    row["not_assessed_reason"] = reason
                else:
                    row["diplotype"] = " OR ".join(f"{x} (hemizygous)" if single else x for x in labels)
                    phen = ["/".join(d.get("phenotypes") or []) for d in dips]
                    row["phenotype"] = " OR ".join(phen) if all(phen) else \
                        "not assigned by the engine"
                    scores = [str(d["activityScore"]) for d in dips if d.get("activityScore") is not None]
                    row["activity_score"] = " OR ".join(scores)
                    funcs = []
                    for d in dips:
                        for a in (d.get("allele1"), d.get("allele2")):
                            if a and a.get("function") and f"{a['name']}: {a['function']}" not in funcs:
                                funcs.append(f"{a['name']}: {a['function']}")
                    row["allele_function"] = "; ".join(funcs)
            rows.append(row)
            for cls_name in pending.get(name, []):
                rows.append(dict(base, row_type="allele class", allele_class=cls_name,
                                 diplotype=rules["pending"], phenotype=rules["pending"],
                                 engine="", engine_version="", engine_data_version=""))
        with open(args.out, "w", newline="") as out:
            out.write(f"# pgx_table.py {__version__}; {rules['engine']} {args.engine_version}, data "
                      f"{report.get('dataVersion', 'not given')}\n")
            if dates:
                out.write("# allele definition dates as the engine's data give them: "
                          + "; ".join(f"{k} {v}" for k, v in sorted(dates.items()) if k in known) + "\n")
            if args.depth_source:
                out.write(f"# gene_mean_depth and subpanel_mean_depth (the gates): {args.depth_source}\n")
            if args.call_depth_source:
                out.write(f"# gene_mean_depth_calls (no gate): {args.call_depth_source}\n")
            out.write(f"# every row: {rules['status']}\n")
            out.write(f"# {rules['origin_note']}\n")
            out.write(f"# sex: {sex['statement']}\n")
            out.write(f"# an entry on {sex['x_chromosome']} outside {sex['x_two_copy_regions_hg38']} is present once in "
                      f"a sample with one {sex['x_chromosome']}: gate {single_gate:g} for its gene interval and its "
                      f"positions (single_x_min_depth), genotype written as hemizygous\n")
            out.write(f"# a missing position is never read as reference; a cell without a value is "
                      f"'{EMPTY}', no cell is empty\n")
            w = csv.DictWriter(out, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
            w.writeheader()
            for row in rows:
                w.writerow({c: (" ".join(str(row.get(c, "")).split()) or EMPTY) for c in COLUMNS})
    except TableError as exc:
        sys.stderr.write(f"pgx_table: {exc}\n")
        return 1
    n_res = sum(r["row_type"] == "entry" and not r.get("not_assessed_reason")
                and r["diplotype"] not in (rules["no_caller"],) for r in rows)
    sys.stderr.write(f"pgx_table: {len(rows)} rows, {n_res} with a result -> {args.out}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
