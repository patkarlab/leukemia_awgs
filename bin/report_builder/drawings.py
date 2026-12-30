#!/usr/bin/env python3
"""
drawings.py

The data the page draws the genome, the chromosomes, the genes and the
rearrangements from, and the files it is kept in. What is drawn as a line of a
table (the arms, the segments, the bins of 1 Mb, the off-target rate) is read
by the page from the tables of the report; here stand the values the report
holds in no table, and the models of the events (event_drawings.py).

  data/drawing/base.js          both references: the chromosomes, their
                                centromeres and bands; the regions of the
                                panel on each; the changes of every hypothesis
                                by the names the pipeline gives them; the
                                allele sites of the whole genome on a grid
  data/drawing/CHROM.js         every allele site of a chromosome (GRCh38) and
                                every bin of its regions (T2T-CHM13), loaded
                                when the chromosome or a gene of it is opened
  data/drawing/genes_CHROM.js   the exons of its genes on both references
  data/drawing/events_NN.js     the models of the events, some hundred a file

A value stands as the source gives it: a share and a log2 ratio in units of
1/10,000, places as whole numbers, each list as the first place and the steps
from it. A cell that is no number is null. No place of one reference is
written for the other.

A report without one of the sources says what is missing; the drawing that
needs it says so in its place. The check of the report makes everything again
(make) and compares it with the files.
"""

from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

import column_store
import event_drawings
import report_config
import table_view

RULES_FILE = "report_drawing_rules.tsv"
RULES_COLUMNS = ["rule", "value", "note"]
FOLDER = "drawing"
CALL = "REPORT_DATA.drawing("
UNITS = 10000
WHOLE_RULES = ("sites_columns", "sites_levels", "events_per_file", "event_spread_bp", "genes_named", "edge_near_bp", "arc_names", "changes_shown",
               "drivers_shown", "genes_of_change", "tool_colour_steps", "final_size_least", "final_size_step")
NUMBER_RULES = ("depth_low", "depth_high", "axis_low", "axis_high", "axis_lowest", "axis_step", "axis_dotted", "copies_within", "tool_z_span", "final_words")
OF = ("colour", "copies", "ink", "tint", "level", "label", "word", "call", "final_size")
COLOURS = ("colour", "copies", "ink", "tint", "level")
COPIES = ("0", "1", "2", "3", "4", "5", "6", "one parent", "not settled")
STATES = ("gain", "loss", "unchanged", "not assessed")
# The files of the rules and references the drawings read, by the names the
# workflow hands them over under (--rule-file).
REFERENCES = {"hg38": {"bands": "copy_number_cytobands", "regions": "hg38", "exons": "transcript_exons_hg38"},
              "t2t": {"bands": "cytoband_bed_t2t", "regions": "t2t_chr", "exons": "transcript_exons_t2t"}}
FINE = "cn_fine_bins"
SITES, BINS, KARYOTYPES = "cn_track_on_target", "gene_bins", "cn_hypothesis_karyotype"
TWO_READ = "cn_track_two_read"
MATE = re.compile(r"^run_mate_\d+$")
CHROMOSOME = re.compile(r"^chr([0-9]+|[A-Z])$")
# The tables of the report whose rows are drawn as events, and the table that
# holds the records of the first.
EVENTS, RECORDS, DUPLICATIONS = "rearrangement_events", "junctions", "duplication_rows"

DrawingError = event_drawings.DrawingError


def read_rules(assets):
    """The rows of the asset table by kind, or None where the folder has none."""
    path = Path(assets) / RULES_FILE
    if not path.is_file():
        return None
    out = {name: {} for name in OF}
    for row in report_config.read_asset(path, RULES_COLUMNS):
        name, value = row["rule"], row["value"].strip()
        head, dot, rest = name.partition(".")
        if dot and head in OF:
            if head in COLOURS and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                raise DrawingError(f"{RULES_FILE}, {name}: a colour is # and six digits, not {value!r}")
            held, name = out[head], rest
            if head == "final_size":
                value = report_config.whole(value, f"{RULES_FILE}, {row['rule']}")
        else:
            held = out
            if name in WHOLE_RULES:
                value = report_config.whole(value, f"{RULES_FILE}, {name}")
            elif name in NUMBER_RULES:
                number = table_view.to_number(value)
                if number is None:
                    raise DrawingError(f"{RULES_FILE}, {name}: a number, not {value!r}")
                value = number
            elif name == "final_sizes":
                value = [report_config.whole(v.strip(), f"{RULES_FILE}, {name}") for v in value.split(",")]
            elif name == "element_classes":
                value = [v.strip() for v in value.split(",") if v.strip()]
            elif name == "arm_columns":
                value = [dict(zip(("column", "heading"), (c.partition("=")[0].strip(), c.partition("=")[2].strip())))
                         for c in value.split("|")]
                if any(not c["column"] or not c["heading"] for c in value):
                    raise DrawingError(f"{RULES_FILE}, {name}: COLUMN=HEADING joined by |")
            elif name == "changes_apart":
                value = [dict(zip(("show", "words"), (c.partition("=")[0].strip(), c.partition("=")[2].strip())))
                         for c in value.split("|")]
                if any(not c["show"] or "{n}" not in c["words"] for c in value):
                    raise DrawingError(f"{RULES_FILE}, {name}: BUTTON=WORDS with {{n}}, joined by |")
            elif name == "highlight_exon_needed":
                if value not in ("yes", "no"):
                    raise DrawingError(f"{RULES_FILE}, {name}: yes or no, not {value!r}")
            elif name not in ("orientation_columns", "hg38_part", "junction_both", "x_chromosome"):
                raise DrawingError(f"{RULES_FILE}: no rule {name}")
        if name in held:
            raise DrawingError(f"{RULES_FILE}, {row['rule']}: listed twice")
        held[name] = value
    absent = [n for n in WHOLE_RULES + NUMBER_RULES + ("element_classes", "orientation_columns", "arm_columns", "changes_apart", "hg38_part",
                                                      "junction_both", "highlight_exon_needed", "x_chromosome", "final_sizes") if n not in out]
    unknown = sorted(set(out["call"].values()) - set(STATES))
    absent += [f"{kind}.{n}" for kind in ("copies", "ink") for n in COPIES if n not in out[kind]]
    if absent or unknown:
        raise DrawingError(f"{RULES_FILE}: no rule {', '.join(absent)}" if absent
                           else f"{RULES_FILE}: the state of a call is {', '.join(STATES)}, not {', '.join(unknown)}")
    return out


def natural(chrom):
    found = CHROMOSOME.match(chrom)
    name = found.group(1) if found else chrom
    return (0, int(name), "") if name.isdigit() else (1, 0, name)


def read_bands(path) -> list:
    """The chromosomes of a reference with their bands and centromere."""
    made = {}
    with open(path, newline="") as fh:
        for cells in csv.reader(fh, delimiter="\t"):
            if len(cells) < 5 or cells[0].startswith("#"):
                continue
            made.setdefault(cells[0], []).append([int(cells[1]), int(cells[2]), cells[3], cells[4]])
    out = []
    for chrom in sorted(made, key=natural):
        bands = sorted(made[chrom])
        middle = [b for b in bands if b[3] == "acen"]
        if not middle:
            continue                       # a sequence without arms is not drawn
        out.append({"name": chrom, "length": bands[-1][1],
                    "centromere": [middle[0][0], middle[-1][1]], "bands": bands})
    return out


def read_regions(path, known=None) -> dict:
    """{name: [[chrom, start, end], ...]} of the intervals of the panel that
    lie on a chromosome with bands; all of them where `known` is not given."""
    out = {}
    for line in Path(path).read_text().splitlines():
        cells = line.split("\t")
        if len(cells) < 4 or line.startswith(("#", "track")) or (known is not None and cells[0] not in known):
            continue
        out.setdefault(cells[3].strip(), []).append([cells[0], int(cells[1]), int(cells[2])])
    return out


def in_units(cell):
    number = table_view.to_number(cell)
    return None if number is None else round(number * UNITS)


def steps(places) -> list:
    """The first place and the steps from each to the next."""
    return [p if i == 0 else p - places[i - 1] for i, p in enumerate(places)]


def one_file(inputs, kind):
    files = inputs.get(kind, [])
    if len(files) > 1:
        raise DrawingError(f"{len(files)} files of kind {kind}; a case has one")
    return column_store.read_source(files[0]) if files else None


def sites_of(inputs) -> dict:
    """{chrom: (places, shares)} of the allele sites, in the order of places."""
    table = one_file(inputs, SITES)
    if table is None:
        return {}
    chrom, pos, share = (table.column(n) for n in ("chrom", "pos", "alt_share_corrected"))
    held = {}
    for r in range(table.rows):
        value = in_units(share[r])
        if value is not None:
            held.setdefault(chrom[r], []).append((int(pos[r]), value))
    out = {}
    for name, sites in held.items():
        sites.sort()
        out[name] = ([p for p, _ in sites], [v for _, v in sites])
    return out


def two_read_of(inputs) -> dict:
    """{chrom: [[start, end, rate, low, high], ...]} of the off-target rate."""
    table = one_file(inputs, TWO_READ)
    if table is None:
        return {}
    cells = [table.column(n) for n in ("chrom", "start", "end", "rate", "interval_low", "interval_high")]
    out = {}
    for r in range(table.rows):
        rate = table_view.to_number(cells[3][r])
        if rate is not None:
            out.setdefault(cells[0][r], []).append(
                [int(cells[1][r]), int(cells[2][r]), rate] + [table_view.to_number(c[r]) for c in cells[4:]])
    return out


def sites_grid(sites, chroms, rules) -> dict:
    """The sites of the whole genome on a grid: {step, columns: {chrom:
    [column, level, column, level, ...]}}, every point once."""
    total = sum(c["length"] for c in chroms)
    step = -(-total // rules["sites_columns"])
    out = {}
    for c in chroms:
        places, shares = sites.get(c["name"], ([], []))
        points = sorted({((p - 1) // step, round(v * rules["sites_levels"] / UNITS)) for p, v in zip(places, shares)})
        out[c["name"]] = [n for point in points for n in point]
    return {"step": step, "levels": rules["sites_levels"], "columns": out}


def bins_of(inputs) -> dict:
    """{chrom: {region: {start, end, own, against, depth, mates}}} of the bins
    of the gene-level step."""
    table = one_file(inputs, BINS)
    if table is None:
        return {}
    names = table.names
    cells = {n: table.column(n) for n in
             ["region", "chrom", "start", "end", "depth", "log2_own", "log2_reference_adjusted"]}
    mates = [table.column(n) for n in names if MATE.match(n)]
    out = {}
    for r in range(table.rows):
        region = out.setdefault(cells["chrom"][r], {}).setdefault(cells["region"][r], {
            "start": [], "end": [], "own": [], "against": [], "depth": [], "mates": [[] for _ in mates]})
        region["start"].append(int(cells["start"][r]))
        region["end"].append(int(cells["end"][r]))
        region["own"].append(in_units(cells["log2_own"][r]))
        region["against"].append(in_units(cells["log2_reference_adjusted"][r]))
        depth = table_view.to_number(cells["depth"][r])
        region["depth"].append(None if depth is None else round(depth * 100))
        for held, mate in zip(region["mates"], mates):
            held.append(in_units(mate[r]))
    for regions in out.values():
        for region in regions.values():
            order = sorted(range(len(region["start"])), key=lambda i: region["start"][i])
            for name in ("start", "end", "own", "against", "depth"):
                region[name] = [region[name][i] for i in order]
            region["mates"] = [[held[i] for i in order] for held in region["mates"]]
            region["size"] = [e - s for s, e in zip(region["start"], region.pop("end"))]
            if len(set(region["size"])) == 1:
                region["size"] = region["size"][:1]
            region["start"] = steps(region["start"])
    return out


def fine_of(inputs) -> tuple:
    """({chrom: {start, value, panel}}, {size, bins, scatter}) of the bins of 100 kb
    that are used: the value in units, as the file gives it, nothing smoothed. The
    scatter is the spread between neighbours of the autosomes; the page says so
    where it is wider than the step between two numbers of copies."""
    source, out, steps_, size = one_file(inputs, FINE), {}, [], None
    if source is None:
        return {}, None
    cells = {n: source.column(n) for n in ("chrom", "start", "end", "panel_bp", "used", "log2_ratio")}
    last = None
    for r in range(source.rows):
        if cells["used"][r] != "yes":
            last = None
            continue
        value = in_units(cells["log2_ratio"][r])
        if value is None:
            last = None
            continue
        chrom, start = cells["chrom"][r], int(cells["start"][r])
        size = size or int(cells["end"][r]) - start
        held = out.setdefault(chrom, {"start": [], "value": [], "panel": []})
        held["start"].append(start)
        held["value"].append(value)
        held["panel"].append(1 if int(cells["panel_bp"][r]) else 0)
        if last and last[0] == chrom and last[1] + size == start and chrom[3:].isdigit():
            steps_.append(abs(value - last[2]))
        last = (chrom, start, value)
    for held in out.values():
        held["start"] = steps(held["start"])
    steps_.sort()
    scatter = round(1.4826 * steps_[len(steps_) // 2] / math.sqrt(2) / UNITS, 4) if steps_ else None
    return out, {"size": size, "bins": sum(len(h["value"]) for h in out.values()), "scatter": scatter}


def changes_of(inputs, cfg, case) -> dict:
    """{hypothesis: [change, ...]} by the karyotype record of each."""
    out = {}
    for path in inputs.get(KARYOTYPES, []):
        record = json.loads(path.read_text())
        terms = {t.get("label"): t for t in record.get("iscn_terms_of_changes") or []}
        made = []
        for a in record.get("abnormalities") or []:
            evidence = a.get("evidence") or {}
            term = terms.get(a["label"], {})
            made.append({"name": a["label"], "kind": a["kind"], "scope": a["scope"], "arm": a["arm"],
                         "chrom": a["chrom"], "start": a["start"], "end": a["end"], "bins": a["bins"],
                         "total": a["total_copies"], "minor": a["minor_copies"], "against": a["copies_against"],
                         "cells": a["cell_fraction"], "cells_interval": a["cell_fraction_interval"],
                         "share": evidence.get("on_target_minor_share"), "sites": evidence.get("on_target_sites"),
                         "iscn": term.get("karyotype_style"), "sequence_based": term.get("sequence_based")})
        out[str(record["hypothesis"])] = made
    return out


# ---------------------------------------------------------------- the events

def event_records(held, row, columns_of) -> list:
    """The caller records of a row of the event table, in its order, with the
    ends as the event has them."""
    records = []
    sides = columns_of["record_sides"][row].split(",")
    for n, r in enumerate(int(x) for x in columns_of["record_rows"][row].split(",")):
        cells = {name: column[r] for name, column in held["columns"].items()}
        swapped = sides[n] == "b"
        a, b = ((cells["chrom_a"], int(cells["pos_a"])), (cells["chrom_b"], int(cells["pos_b"])))
        records.append({"cells": cells, "swapped": swapped, "a": b if swapped else a, "b": a if swapped else b})
    return records


def record_columns(names, rules) -> tuple:
    callers = [n for n in names if n.startswith(rules["orientation_columns"])]
    wanted = ["sv_type", "sv_len", "chrom_a", "pos_a", "gene_a", "gene_a_source", "band_a", "chrom_b", "pos_b",
              "gene_b", "gene_b_source", "band_b", "anchor", "anchor_class", "support_reads",
              "caller_orientations_agree"]
    return callers, [n for n in wanted + callers if n in names]


def events_of(held, exons, rules, words, known) -> tuple:
    """(the models in the order of the tables, {table: {key: number}}).
    `known` holds the chromosomes of each reference: an event with an end on
    another sequence has a model that says so and nothing else."""
    models, at = [], {}
    if EVENTS in held and RECORDS in held and "t2t" in exons:
        table, source = held[EVENTS], held[RECORDS]
        callers, names = record_columns(source["names"], rules)
        absent = [n for n in ("record_rows", "record_sides", "event_id", "event_name", "side_a_name", "side_b_name")
                  if n not in table["names"]]
        if absent:
            raise DrawingError(f"table {EVENTS} has no column {', '.join(absent)}")
        columns_of = {n: table["column"](n) for n in ("record_rows", "record_sides", "event_id", "event_name")}
        records = {"columns": {n: source["column"](n) for n in names}}
        at[EVENTS] = {}
        for row in range(table["rows"]):
            key = columns_of["event_id"][row]
            at[EVENTS][key] = len(models)
            own, name = event_records(records, row, columns_of), columns_of["event_name"][row]
            models.append(event_drawings.event_model(key, name, own, callers, exons["t2t"], rules, words, "t2t")
                          if all(r[s][0] in known["t2t"] for r in own for s in ("a", "b"))
                          else {"key": key, "name": name, "reference": "t2t", "kind": "not drawn", "settled": False,
                                "why": words["no_chromosome"], "ends": [], "junctions": []})
    if DUPLICATIONS in held:
        table = held[DUPLICATIONS]
        cells = {n: table["column"](n) for n in ("row_id", "kind", "gene", "chrom", "start", "end", "length")}
        at[DUPLICATIONS] = {}
        for row in range(table["rows"]):
            reference = "hg38" if cells["kind"][row] == rules["hg38_part"] else "t2t"
            start, end, length = (table_view.to_number(cells[n][row]) for n in ("start", "end", "length"))
            if reference not in exons or start is None or cells["chrom"][row] not in known[reference]:
                continue
            at[DUPLICATIONS][cells["row_id"][row]] = len(models)
            models.append(event_drawings.duplication_model(
                cells["row_id"][row], cells["gene"][row], cells["chrom"][row], int(start), int(length or 1),
                None if end is None else int(end), exons[reference], rules, reference))
    return models, at


def genes_by_chrom(models, regions, exons) -> dict:
    """{chrom: {gene: {reference: exons or None}}}: the genes of the panel's
    regions and those the events read, each where it lies."""
    wanted = {name: set() for name in exons}
    for reference, held in exons.items():
        for places in regions[reference].values():
            for chrom, start, end in places:
                wanted[reference].update((t.gene, t.chrom) for t in held.over(chrom, start, end))
        for model in models:
            if model["reference"] == reference:
                wanted[reference].update(event_drawings.genes_of(model))
    out = {}
    for reference, pairs in wanted.items():
        for gene, chrom in pairs:
            found = exons[reference].of(gene, chrom)
            if found is not None:
                out.setdefault(chrom, {}).setdefault(found.gene, {})[reference] = found.record()
    # A gene of the panel is drawn from both references: the exons of a gene
    # that one of them asks for are taken from the other too.
    for chrom, genes in out.items():
        for gene, held in genes.items():
            for reference in exons:
                if reference not in held:
                    found = exons[reference].of(gene, chrom)
                    held[reference] = found.record() if found else None
    return out


def region_list(regions) -> list:
    """The regions of the panel in the order of the genome (T2T-CHM13), each
    with its place on both references; a region with two places on one has a
    row for each."""
    out = []
    for name in dict.fromkeys(list(regions.get("t2t", {})) + list(regions.get("hg38", {}))):
        on_t2t, on_hg38 = regions.get("t2t", {}).get(name, []), regions.get("hg38", {}).get(name, [])
        for n in range(max(len(on_t2t), len(on_hg38))):
            out.append({"name": name, "t2t": on_t2t[n] if n < len(on_t2t) else None,
                        "hg38": on_hg38[n] if n < len(on_hg38) else None})
    return sorted(out, key=lambda r: (natural((r["t2t"] or r["hg38"])[0]), (r["t2t"] or r["hg38"])[1], r["name"]))


# ------------------------------------------------------------------- the files

def make(cfg, inputs, held, rule_files, case):
    """(entry of the manifest, {file: payload}), or (None, {}) where the
    folder of assets has no rules for drawings. `held` holds the tables of
    the report ({id: {rows, names, column}})."""
    rules = read_rules(cfg.assets)
    if rules is None:
        return None, {}
    entry = {"rules": rules, "missing": [], "files": {}}
    bands, regions, exons = {}, {}, {}
    for name, files in REFERENCES.items():
        absent = [files[k] for k in ("bands", "regions", "exons") if files[k] not in rule_files]
        if absent:
            entry["missing"].append({"reference": name, "files": absent})
            continue
        bands[name] = read_bands(rule_files[files["bands"]])
        regions[name] = read_regions(rule_files[files["regions"]], {c["name"] for c in bands[name]})
        exons[name] = event_drawings.Exons(rule_files[files["exons"]])
    if len(bands) != len(REFERENCES):
        return dict(entry, status="not run", rules=rules), {}
    event_drawings.mark_stumps(exons.values())
    sites, bins, two_read = sites_of(inputs), bins_of(inputs), two_read_of(inputs)
    fine, of_fine = fine_of(inputs)
    models, at = events_of(held, exons, rules, rules["word"],
                           {name: {c["name"] for c in held_bands} for name, held_bands in bands.items()})
    files = {"base.js": ("base", {
        "references": bands, "regions": region_list(regions), "changes": changes_of(inputs, cfg, case),
        "sites": sites_grid(sites, bands["hg38"], rules), "fine": of_fine})}
    entry["files"]["base"] = "base.js"
    genes = genes_by_chrom(models, regions, exons)
    entry["files"]["chrom"], entry["files"]["genes"] = {}, {}
    for chrom in [c["name"] for c in bands["hg38"]]:
        places, shares = sites.get(chrom, ([], []))
        # every chromosome opens: one without data says so in its place
        files[f"{chrom}.js"] = (f"chrom:{chrom}", {
            "sites": {"pos": steps(places), "share": shares}, "bins": bins.get(chrom, {}),
            "two_read": two_read.get(chrom, []), "fine": fine.get(chrom)})
        entry["files"]["chrom"][chrom] = f"{chrom}.js"
        if chrom in genes:
            files[f"genes_{chrom}.js"] = (f"genes:{chrom}", dict(sorted(genes[chrom].items())))
            entry["files"]["genes"][chrom] = f"genes_{chrom}.js"
    size = rules["events_per_file"]
    entry["files"]["events"] = []
    for n in range(0, len(models), size):
        name = f"events_{n // size + 1:03d}.js"
        files[name] = (f"events:{n // size}", models[n:n + size])
        entry["files"]["events"].append(name)
    files["index.js"] = ("index", at)
    entry["files"]["index"] = "index.js"
    entry["counts"] = {"events": len(models), "sites": sum(len(p) for p, _ in sites.values()),
                       "bins": sum(len(r["start"]) for c in bins.values() for r in c.values()),
                       "changes": {}}
    entry["status"] = "built"
    return entry, files


def file_text(name, payload) -> str:
    return (CALL + json.dumps(name) + ","
            + column_store.SCHEME.sub("", json.dumps(payload, ensure_ascii=True, separators=(",", ":"))) + ");\n")


def write(files, out):
    folder = Path(out) / "data" / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    for name, (called, payload) in files.items():
        (folder / name).write_text(file_text(called, payload))
